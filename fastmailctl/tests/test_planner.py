import pytest
from helpers import mailbox, snapshot

from fastmailctl.errors import FastmailError
from fastmailctl.mailboxes.models import (
    Binding,
    MailboxSpec,
    Update,
)
from fastmailctl.mailboxes.planner import deletion_warning, diff, export, plan


def test_rename_and_sort_reset_are_updates() -> None:
    changes = plan(
        snapshot(mailbox()),
        (MailboxSpec("Purchases", sort_order=0, id="one"),),
    )
    assert changes.updates[0].fields == {"name": "Purchases", "sortOrder": 0}
    assert not changes.creates and not changes.deletes
    assert '-name = "Receipts"' in diff(changes)
    assert '+name = "Purchases"' in diff(changes)


def test_reviewed_update_is_read_only() -> None:
    fields = {"name": "Purchases"}
    update = Update("one", fields)
    fields["name"] = "Other"

    with pytest.raises(TypeError):
        update.fields["name"] = "Other"  # ty: ignore[invalid-assignment]

    assert update.fields == {"name": "Purchases"}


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

    with pytest.raises(FastmailError, match="removed parent"):
        plan(state, (MailboxSpec("Child", id="child", parent_id="one"),))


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
    with pytest.raises(FastmailError, match="Cannot adopt"):
        plan(snapshot(mailbox()), (MailboxSpec("Receipts", sort_order=20),))


def test_same_name_in_different_parents_is_unambiguous_by_id() -> None:
    state = snapshot(mailbox(), mailbox("child", "Receipts", parent_id="one"))
    changes = plan(
        state,
        (
            MailboxSpec("Receipts", id="one"),
            MailboxSpec("Receipts", id="child", parent_id="one"),
        ),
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
    with pytest.raises(FastmailError, match=message):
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

    with pytest.raises(FastmailError):
        plan(state, (MailboxSpec("Inbox", id=mailbox_id),))


def test_system_name_in_different_parent_is_allowed() -> None:
    state = snapshot(
        mailbox("inbox", "Inbox", role="inbox"),
        mailbox("child", "Receipts", parent_id="inbox"),
    )
    changes = plan(state, (MailboxSpec("Inbox", id="child", parent_id="inbox"),))
    assert changes.updates[0].fields == {"name": "Inbox"}


def test_nested_export_roundtrips_and_detects_parent_drift() -> None:
    from fastmailctl.mailboxes.config import parse, serialize

    state = snapshot(mailbox(), mailbox("card", "Card", parent_id="one"))
    specs = parse(serialize(export(state)))
    assert next(s.parent_id for s in specs if s.id == "card") == "one"
    assert not plan(state, specs).has_writes

    changes = plan(snapshot(mailbox(), mailbox("card", "Card")), specs)
    assert changes.updates[0].fields == {"parentId": "one"}
    assert '+parentId = "one"' in diff(changes)


def test_nested_creation_and_recovery_use_parent_and_name() -> None:
    parent = MailboxSpec("Receipts", id="one")
    other = MailboxSpec("Card", id="two")
    specs = (MailboxSpec("Card", parent_id="one"), other, parent)
    existing = (mailbox(), mailbox("two", "Card"))
    changes = plan(snapshot(*existing), specs)
    assert changes.creates[0].spec == specs[0]

    recovered = plan(
        snapshot(*existing, mailbox("card", "Card", parent_id="one")), specs
    )
    assert recovered.bindings == (Binding(0, "card"),)
    assert not recovered.has_writes


def test_move_out_of_removed_parent_keeps_child_id() -> None:
    state = snapshot(mailbox(), mailbox("child", "Card", parent_id="one"))
    changes = plan(state, (MailboxSpec("Card", id="child"),))
    assert changes.updates[0].id == "child"
    assert changes.updates[0].fields == {"parentId": None}
    assert [m.id for m in changes.deletes] == ["one"]
    assert '-parentId = "one"' in diff(changes)


def test_new_parent_must_exist_and_survive_the_plan() -> None:
    for state in (snapshot(), snapshot(mailbox())):
        with pytest.raises(FastmailError, match="Unknown or removed parent"):
            plan(state, (MailboxSpec("Card", parent_id="one"),))


@pytest.mark.parametrize("parent", ["one", "child"])
def test_reject_hierarchy_cycles(parent: str) -> None:
    state = snapshot(mailbox(), mailbox("child", "Card", parent_id="one"))
    specs = (
        MailboxSpec("Receipts", id="one", parent_id=parent),
        MailboxSpec("Card", id="child", parent_id="one"),
    )
    with pytest.raises(FastmailError, match="Cycle"):
        plan(state, specs)


def test_move_cannot_duplicate_a_sibling() -> None:
    state = snapshot(
        mailbox(), mailbox("card", "Card", parent_id="one"), mailbox("two", "Card")
    )
    with pytest.raises(FastmailError, match="Duplicate sibling"):
        plan(
            state,
            (
                MailboxSpec("Receipts", id="one"),
                MailboxSpec("Card", id="card"),
                MailboxSpec("Card", id="two"),
            ),
        )


def test_check_rights_only_for_new_or_moved_children() -> None:
    locked = mailbox(may_create_child=False)
    parent = MailboxSpec("Receipts", id="one")
    child = MailboxSpec("Card", id="child", parent_id="one")
    current = mailbox("child", "Card", parent_id="one")
    assert not plan(snapshot(locked, current), (parent, child)).has_writes

    with pytest.raises(FastmailError, match="Cannot add a child"):
        plan(snapshot(locked), (parent, MailboxSpec("Card", parent_id="one")))
    with pytest.raises(FastmailError, match="Cannot add a child"):
        plan(snapshot(locked, mailbox("child", "Card")), (parent, child))
    with pytest.raises(FastmailError, match="Cannot rename or move"):
        plan(
            snapshot(mailbox(), mailbox("child", "Card", may_rename=False)),
            (parent, child),
        )
