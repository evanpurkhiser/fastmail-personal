from dataclasses import dataclass, field

from dataclasses_json import config
from fastmail_sieve.fastmail import jmap
from jmapc import Client, Mailbox
from jmapc.api import APIRequest, decode_method_responses
from jmapc.constants import JMAP_URN_CORE
from jmapc.errors import Error
from jmapc.methods import (
    MailboxGet,
    MailboxGetResponse,
    MailboxSet,
    MailboxSetResponse,
    Method,
    ResponseOrError,
)

from ..credentials import SessionCredentials
from ..errors import ErrorCode, FastmailError
from .models import (
    ApplyResult,
    Binding,
    Failure,
    Plan,
    RemoteMailbox,
    Snapshot,
)

PROPERTIES = ["id", "name", "parentId", "role", "sortOrder", "totalEmails", "myRights"]


@dataclass
class WireMailbox(Mailbox):
    sort_order: int | None = None
    my_rights: dict[str, bool] | None = None


def _decode_mailboxes(rows: list[dict[str, object]]) -> list[Mailbox]:
    return [WireMailbox.from_dict(row) for row in rows]


@dataclass
class WireGetResponse(MailboxGetResponse):
    """Extend jmapc's process-wide decoder while preserving partial responses.

    jmapc registers response subclasses globally and discards unknown properties.
    Keep the stock response/model contract for other callers, retain myRights,
    and validate the required mailbox properties at the adapter boundary.
    """

    data: list[Mailbox] = field(
        metadata=config(field_name="list", decoder=_decode_mailboxes)
    )


def _remote_mailbox(mailbox: Mailbox) -> RemoteMailbox:
    if (
        not isinstance(mailbox, WireMailbox)
        or not mailbox.id
        or mailbox.name is None
        or mailbox.sort_order is None
        or mailbox.total_emails is None
        or mailbox.my_rights is None
    ):
        raise FastmailError(ErrorCode.API, "Incomplete Mailbox/get object.")

    return RemoteMailbox(
        id=mailbox.id,
        name=mailbox.name,
        sort_order=mailbox.sort_order,
        parent_id=mailbox.parent_id,
        role=mailbox.role,
        total_emails=mailbox.total_emails,
        may_delete=mailbox.my_rights.get("mayDelete", False),
        may_rename=mailbox.my_rights.get("mayRename", False),
        may_create_child=mailbox.my_rights.get("mayCreateChild", False),
    )


@dataclass(slots=True)
class SessionClient:
    """Use the same primary account and HTTP transport as Sieve."""

    credentials: SessionCredentials = field(repr=False)
    account_id: str
    max_objects_in_set: int

    @classmethod
    def connect(cls, credentials: SessionCredentials) -> SessionClient:
        session = jmap.get_session(credentials)
        try:
            account = session["primaryAccounts"][jmap.MAIL]
            limit = session["capabilities"][JMAP_URN_CORE]["maxObjectsInSet"]
        except KeyError, TypeError:
            raise FastmailError(ErrorCode.API, "Incomplete JMAP session.") from None

        if (
            not isinstance(account, str)
            or not account
            or type(limit) is not int
            or limit < 1
        ):
            raise FastmailError(ErrorCode.API, "Invalid JMAP account or batch limit.")

        return cls(credentials, account, limit)

    def request(self, method: Method) -> ResponseOrError:
        request = APIRequest.from_calls(self.account_id, method)
        name, args, ref = request.method_calls[0]

        try:
            result = jmap.invoke(self.credentials, request.using, name, args)
        except jmap.MethodError as error:
            return Error(type=error.type)

        if result.get("accountId") != self.account_id:
            raise FastmailError(ErrorCode.CONFLICT, "Unexpected mailbox account.")

        return decode_method_responses([(name, result, ref)])[0].response


@dataclass(slots=True)
class FastmailAPI:
    client: Client | SessionClient = field(repr=False)

    @classmethod
    def from_token(cls, token: str) -> FastmailAPI:
        return cls(Client.create_with_api_token("api.fastmail.com", token))

    def close(self) -> None:
        if isinstance(self.client, Client):
            self.client.requests_session.close()

    def _request(self, method: Method) -> ResponseOrError:
        try:
            if isinstance(self.client, SessionClient):
                return self.client.request(method)

            return self.client.request(method, single_response=True)
        except FastmailError:
            raise
        except Exception as error:
            # HTTP exceptions may retain authenticated requests. Never render them.
            raise FastmailError(
                ErrorCode.API, f"JMAP request failed ({type(error).__name__})."
            ) from None

    def get(self) -> Snapshot:
        response = self._request(MailboxGet(ids=None, properties=PROPERTIES))

        if isinstance(response, Error):
            raise FastmailError(ErrorCode.API, f"Mailbox/get failed: {response.type}")

        if (
            not isinstance(response, WireGetResponse)
            or not response.state
            or not response.account_id
        ):
            raise FastmailError(ErrorCode.API, "Incomplete Mailbox/get response.")

        if response.not_found:
            raise FastmailError(ErrorCode.API, "Mailbox/get returned missing objects.")

        rows = tuple(_remote_mailbox(mailbox) for mailbox in response.data)

        if len({m.id for m in rows}) != len(rows):
            raise FastmailError(ErrorCode.API, "Mailbox/get returned duplicate IDs.")

        return Snapshot(
            account_id=response.account_id,
            state=response.state,
            mailboxes=rows,
        )

    def check_batch_size(self, count: int) -> None:
        limit = (
            self.client.max_objects_in_set
            if isinstance(self.client, SessionClient)
            else self.client.jmap_session.capabilities.core.max_objects_in_set
        )

        if count > limit:
            raise FastmailError(
                ErrorCode.CONFIG, "Plan exceeds the server's batch limit."
            )

    def apply(self, plan: Plan) -> ApplyResult:
        if not plan.has_writes:
            return ApplyResult()

        if plan.account_id != self.client.account_id:
            raise FastmailError(ErrorCode.CONFLICT, "Plan belongs to another account.")

        self.check_batch_size(len(plan.creates) + len(plan.updates) + len(plan.deletes))
        response = self._request(
            MailboxSet(
                if_in_state=plan.state,
                create={
                    f"new{c.index}": Mailbox(
                        name=c.spec.name,
                        parent_id=c.spec.parent_id,
                        sort_order=c.spec.sort_order,
                        is_subscribed=True,
                    )
                    for c in plan.creates
                }
                or None,
                update={u.id: dict(u.fields) for u in plan.updates} or None,
                destroy=[m.id for m in plan.deletes] or None,
                on_destroy_remove_emails=bool(plan.deletes),
            )
        )

        if isinstance(response, Error):
            code = (
                ErrorCode.CONFLICT
                if response.type == "stateMismatch"
                else ErrorCode.API
            )
            raise FastmailError(code, f"Mailbox/set failed: {response.type}")

        if not isinstance(response, MailboxSetResponse):
            raise FastmailError(ErrorCode.API, "Unexpected Mailbox/set response.")

        return decode_set_result(plan, response)


def decode_set_result(plan: Plan, response: MailboxSetResponse) -> ApplyResult:
    bindings: list[Binding] = []
    failures: list[Failure] = []

    for creation in plan.creates:
        reference = f"new{creation.index}"
        created = (response.created or {}).get(reference)

        if created is not None and created.id:
            bindings.append(Binding(creation.index, created.id))
            continue

        error = (response.not_created or {}).get(reference)
        failures.append(
            Failure("create", reference, error.type if error else "missingResult")
        )

    updated = frozenset(response.updated or {})
    deleted = frozenset(response.destroyed or [])

    for update in plan.updates:
        if update.id not in updated:
            error = (response.not_updated or {}).get(update.id)
            failures.append(
                Failure("update", update.id, error.type if error else "missingResult")
            )

    for mailbox in plan.deletes:
        if mailbox.id not in deleted:
            error = (response.not_destroyed or {}).get(mailbox.id)
            failures.append(
                Failure("delete", mailbox.id, error.type if error else "missingResult")
            )

    return ApplyResult(
        bindings=tuple(bindings),
        failures=tuple(failures),
        updated=updated,
        deleted=deleted,
    )
