from dataclasses import dataclass, field
from enum import StrEnum
from typing import Protocol, TypedDict


class ErrorCode(StrEnum):
    CONFIG = "config"
    CONFLICT = "conflict"
    API = "api"
    VERIFICATION = "verification"


class SyncError(Exception):
    def __init__(self, code: ErrorCode, message: str) -> None:
        self.code = code
        super().__init__(message)


@dataclass(frozen=True, slots=True)
class MailboxSpec:
    """Desired fields; omitted sort order stays unmanaged on existing mailboxes.

    An absent ID requests creation or recovery of a matching sibling.
    """

    name: str
    sort_order: int | None = None
    id: str | None = None
    parent_id: str | None = None


@dataclass(frozen=True, slots=True)
class RemoteMailbox:
    id: str
    name: str
    sort_order: int
    parent_id: str | None = None
    role: str | None = None
    total_emails: int = 0
    may_delete: bool = False
    may_rename: bool = False
    may_create_child: bool = False

    @property
    def protected(self) -> bool:
        return self.role is not None


@dataclass(frozen=True, slots=True)
class Snapshot:
    account_id: str
    state: str
    mailboxes: tuple[RemoteMailbox, ...]


@dataclass(frozen=True, slots=True)
class Binding:
    """A server ID paired with its entry index in the original TOML file."""

    index: int
    id: str


@dataclass(frozen=True, slots=True)
class Creation:
    index: int
    spec: MailboxSpec


class MailboxPatch(TypedDict, total=False):
    """JMAP patch properties; an absent key leaves the server value unchanged."""

    name: str
    sortOrder: int
    parentId: str | None


@dataclass(frozen=True, slots=True)
class Update:
    id: str
    fields: MailboxPatch


@dataclass(frozen=True, slots=True)
class Plan:
    """Changes against one account state, applied once using JMAP ifInState."""

    account_id: str
    state: str
    before: tuple[MailboxSpec, ...]
    after: tuple[MailboxSpec, ...]
    creates: tuple[Creation, ...] = ()
    updates: tuple[Update, ...] = ()
    deletes: tuple[RemoteMailbox, ...] = ()
    bindings: tuple[Binding, ...] = ()

    @property
    def has_writes(self) -> bool:
        return bool(self.creates or self.updates or self.deletes)


@dataclass(frozen=True, slots=True)
class Failure:
    operation: str
    reference: str
    error_type: str


@dataclass(frozen=True, slots=True)
class ApplyResult:
    bindings: tuple[Binding, ...] = ()
    failures: tuple[Failure, ...] = ()
    updated: frozenset[str] = field(default_factory=frozenset)
    deleted: frozenset[str] = field(default_factory=frozenset)


class MailboxAPI(Protocol):
    def get(self) -> Snapshot: ...

    def apply(self, plan: Plan) -> ApplyResult: ...
