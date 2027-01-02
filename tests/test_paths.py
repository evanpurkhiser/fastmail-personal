import pytest

from fastmail_sync.mailboxes.models import MailboxSpec
from fastmail_sync.mailboxes.paths import mailbox_paths


def test_parent_cycle_rejects_the_path() -> None:
    with pytest.raises(ValueError, match="hierarchy"):
        mailbox_paths((MailboxSpec("A", id="a", parent_id="a"),))


def test_dotted_name_cannot_shadow_a_nested_label() -> None:
    labels = (
        MailboxSpec("A.B", id="flat"),
        MailboxSpec("A", id="parent"),
        MailboxSpec("B", id="child", parent_id="parent"),
    )
    with pytest.raises(ValueError, match="Ambiguous"):
        mailbox_paths(labels)
