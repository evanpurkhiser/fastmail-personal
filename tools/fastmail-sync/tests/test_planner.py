import pytest
from helpers import mailbox, snapshot

from fastmail_sync.models import (
    Binding,
    MailboxSpec,
    SyncError,
)
from fastmail_sync.planner import deletion_warning, diff, export, plan


def test_rename_and_sort_reset_are_updates() -> None:
    changes = plan(
        snapshot(mailbox()),
        (MailboxSpec("Purchases", sort_order=0, id="one"),),
    )
    assert changes.updates[0].fields == {"name": "Purchases", "sortOrder": 0}
    assert not changes.creates and not changes.deletes
    assert '-name = "Receipts"' in diff(changes)
    assert '+name = "Purchases"' in diff(changes)


def test_optional_fields_do_not_reset_remote_values() -> None:
    changes = plan(snapshot(mailbox()), (MailboxSpec("Receipts", id="one"),))
    assert not changes.has_writes
    assert diff(changes) == ""


def test_removal_deletes_custom_mailboxes_but_preserves_system_mailboxes() -> None:
    state = snapshot(mailbox(), mailbox("inbox", "Inbox", role="inbox"))
    changes = plan(state, (MailboxSpec("New"),))
    assert [m.id for m in changes.deletes] == ["one"]
    assert changes.creates[0].spec.name == "New"


def test_nested_deletion_is_child_first() -> None:
    changes = plan(
        snapshot(mailbox(), mailbox("child", "Child", parent_id="one")),
        (),
        allow_empty=True,
    )
    assert [m.id for m in changes.deletes] == ["child", "one"]


def test_retained_child_prevents_parent_deletion() -> None:
    state = snapshot(mailbox(), mailbox("child", "Child", parent_id="one"))

    with pytest.raises(SyncError, match="parent of retained"):
        plan(state, (MailboxSpec("Child", id="child"),))


def test_deletion_warning_counts_memberships_not_unique_messages() -> None:
    changes = plan(snapshot(mailbox(total_emails=12)), (), allow_empty=True)
    assert "12 message memberships" in deletion_warning(changes)
    assert "deletes messages" in deletion_warning(changes)


def test_adopt_idless_entry_after_lost_writeback() -> None:
    changes = plan(snapshot(mailbox()), (MailboxSpec("Receipts", sort_order=10),))
    assert changes.bindings == (Binding(0, "one"),)
    assert not changes.has_writes
    assert diff(changes) == ""


def test_adoption_refuses_mismatched_sort_order() -> None:
    with pytest.raises(SyncError, match="Cannot adopt"):
        plan(snapshot(mailbox()), (MailboxSpec("Receipts", sort_order=20),))


def test_same_name_in_different_parents_is_unambiguous_by_id() -> None:
    state = snapshot(mailbox(), mailbox("child", "Receipts", parent_id="one"))
    changes = plan(
        state, (MailboxSpec("Receipts", id="one"), MailboxSpec("Receipts", id="child"))
    )
    assert not changes.has_writes


@pytest.mark.parametrize(
    "specs, message",
    [
        ((), "Empty config"),
        ((MailboxSpec("A", id="missing"),), "Unknown mailbox ID"),
        (
            (MailboxSpec("A", id="one"), MailboxSpec("B", id="one")),
            "Duplicate mailbox IDs",
        ),
        ((MailboxSpec("New"), MailboxSpec("New")), "Duplicate sibling name"),
        ((MailboxSpec("Inbox", id="inbox"),), "System mailbox"),
    ],
)
def test_reject_unsafe_plans(specs: tuple[MailboxSpec, ...], message: str) -> None:
    with pytest.raises(SyncError, match=message):
        plan(snapshot(mailbox(), mailbox("inbox", "Inbox", role="inbox")), specs)


def test_export_excludes_system_mailboxes() -> None:
    result = export(snapshot(mailbox(), mailbox("inbox", "Inbox", role="inbox")))
    assert result == (MailboxSpec("Receipts", sort_order=10, id="one"),)


@pytest.mark.parametrize("mailbox_id", [None, "one"])
def test_system_name_collision_blocks_plan_with_deletions(
    mailbox_id: str | None,
) -> None:
    state = snapshot(
        mailbox(),
        mailbox("inbox", "Inbox", role="inbox"),
        mailbox("removed", "Important", total_emails=12),
    )

    with pytest.raises(SyncError):
        plan(state, (MailboxSpec("Inbox", id=mailbox_id),))


def test_system_name_in_different_parent_is_allowed() -> None:
    state = snapshot(
        mailbox("inbox", "Inbox", role="inbox"),
        mailbox("child", "Receipts", parent_id="inbox"),
    )
    changes = plan(state, (MailboxSpec("Inbox", id="child"),))
    assert changes.updates[0].fields == {"name": "Inbox"}


def test_nested_export_roundtrips_and_detects_parent_drift() -> None:
    from fastmail_sync.config import parse, serialize

    state = snapshot(mailbox(), mailbox("card", "Card", parent_id="one"))
    specs = parse(serialize(export(state)))
    assert next(s.parent_id for s in specs if s.id == "card") == "one"
    assert not plan(state, specs).has_writes

    with pytest.raises(SyncError, match="Parent changed"):
        plan(snapshot(mailbox(), mailbox("card", "Card")), specs)
