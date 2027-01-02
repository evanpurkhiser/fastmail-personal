from pathlib import Path

from fastmailctl.mailboxes.models import RemoteMailbox, Snapshot

ROOT = Path(__file__).resolve().parents[2]


def mailbox(
    mailbox_id: str = "one",
    name: str = "Receipts",
    *,
    parent_id: str | None = None,
    role: str | None = None,
    total_emails: int = 0,
    may_delete: bool = True,
    may_rename: bool = True,
    may_create_child: bool = True,
) -> RemoteMailbox:
    return RemoteMailbox(
        id=mailbox_id,
        name=name,
        sort_order=10,
        parent_id=parent_id,
        role=role,
        total_emails=total_emails,
        may_delete=may_delete,
        may_rename=may_rename,
        may_create_child=may_create_child,
    )


def snapshot(*mailboxes: RemoteMailbox) -> Snapshot:
    return Snapshot(
        account_id="account",
        state="state1",
        mailboxes=mailboxes,
    )
