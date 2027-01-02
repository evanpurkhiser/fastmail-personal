from collections.abc import Callable
from dataclasses import dataclass

from ..errors import ErrorCode, SyncError
from .config import ConfigFile, write_ids
from .models import ApplyResult, MailboxAPI, Plan, RemoteMailbox
from .planner import plan


@dataclass(frozen=True, slots=True)
class SyncResult:
    plan: Plan
    result: ApplyResult
    config: ConfigFile


def synchronize(
    api: MailboxAPI,
    config: ConfigFile,
    *,
    write: bool = False,
    allow_empty: bool = False,
    delete_ids: frozenset[str] = frozenset(),
    on_plan: Callable[[Plan], None] | None = None,
) -> SyncResult:
    """Apply one state-guarded batch and verify the managed fields converge.

    Save recovered IDs before mutation and successful creation IDs before
    reporting partial failures. The remote batch and local file write cannot be
    atomic together; a later run can recover matching ID-less entries.
    """

    changes = plan(api.get(), config.specs, allow_empty=allow_empty)

    if on_plan:
        on_plan(changes)

    check_approvals(changes, delete_ids)

    if (changes.creates or changes.bindings) and not write:
        raise SyncError(ErrorCode.CONFIG, "New or adopted mailboxes require --write.")

    batch = apply_batch(api, config, changes)

    if changes.has_writes:
        verify(api, batch, allow_empty=allow_empty)

    return batch


def check_approvals(changes: Plan, delete_ids: frozenset[str]) -> None:
    if delete_ids != {mailbox.id for mailbox in changes.deletes}:
        raise SyncError(
            ErrorCode.CONFIG,
            "Deletion approvals must match the plan. Review it and pass "
            "--delete ID for each label to remove.",
        )


def verify(
    api: MailboxAPI,
    batch: SyncResult,
    *,
    allow_empty: bool,
    pending: tuple[RemoteMailbox, ...] = (),
) -> Plan:
    remaining = plan(api.get(), batch.config.specs, allow_empty=allow_empty)

    # Moving an ancestor can change deletion order without changing its members.
    if (
        remaining.account_id != batch.plan.account_id
        or remaining.creates
        or remaining.updates
        or remaining.bindings
        or {m.id: m for m in remaining.deletes} != {m.id: m for m in pending}
    ):
        raise SyncError(
            ErrorCode.VERIFICATION,
            "Remote configuration did not converge. Review the diff.",
        )

    return remaining


def apply_batch(api: MailboxAPI, config: ConfigFile, changes: Plan) -> SyncResult:
    if config.path.is_symlink() or config.path.read_text() != config.text:
        raise SyncError(ErrorCode.CONFLICT, "Config changed before apply; rerun.")

    config = write_ids(config, changes.bindings)
    result = api.apply(changes) if changes.has_writes else ApplyResult()
    config = write_ids(config, result.bindings)

    if result.failures:
        details = "; ".join(
            f"{f.operation} {f.reference}: {f.error_type}" for f in result.failures
        )
        raise SyncError(
            ErrorCode.API, f"Partial apply; successful IDs saved. {details}"
        )

    return SyncResult(changes, result, config)
