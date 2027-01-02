from dataclasses import dataclass, replace
from pathlib import Path

import pytest
from helpers import mailbox, snapshot

from fastmail_sync.errors import SyncError
from fastmail_sync.mailboxes.config import load, serialize
from fastmail_sync.mailboxes.models import (
    ApplyResult,
    Binding,
    Failure,
    MailboxSpec,
    Plan,
    Snapshot,
)
from fastmail_sync.mailboxes.sync import synchronize


@dataclass
class FakeAPI:
    state: Snapshot
    result: ApplyResult
    next_state: Snapshot
    writes: int = 0

    def check_batch_size(self, count: int) -> None:
        assert count <= 100

    def get(self) -> Snapshot:
        return self.state

    def apply(self, plan: Plan) -> ApplyResult:
        assert plan.state == self.state.state
        self.writes += 1
        self.state = self.next_state
        return self.result


def test_create_writeback_and_second_run_noop(tmp_path: Path) -> None:
    path = tmp_path / "mailboxes.toml"
    path.write_text(serialize((MailboxSpec("Receipts"),)))
    api = FakeAPI(
        snapshot(), ApplyResult(bindings=(Binding(0, "one"),)), snapshot(mailbox())
    )
    result = synchronize(api, load(path), write=True)
    assert result.config.specs[0].id == "one"
    synchronize(api, load(path), write=True)
    assert api.writes == 1


def test_persist_successful_creation_on_partial_failure(tmp_path: Path) -> None:
    path = tmp_path / "mailboxes.toml"
    path.write_text(serialize((MailboxSpec("Receipts"), MailboxSpec("Other"))))
    api = FakeAPI(
        snapshot(),
        ApplyResult((Binding(0, "one"),), (Failure("create", "new1", "forbidden"),)),
        snapshot(mailbox()),
    )

    with pytest.raises(SyncError, match="Partial apply"):
        synchronize(api, load(path), write=True)

    assert load(path).specs[0].id == "one"
    assert load(path).specs[1].id is None


def test_create_requires_write_before_remote_mutation(tmp_path: Path) -> None:
    path = tmp_path / "mailboxes.toml"
    path.write_text(serialize((MailboxSpec("New"),)))
    api = FakeAPI(snapshot(), ApplyResult(), snapshot())

    with pytest.raises(SyncError, match="require --write"):
        synchronize(api, load(path))

    assert api.writes == 0


def test_config_edit_during_planning_aborts(tmp_path: Path) -> None:
    path = tmp_path / "mailboxes.toml"
    path.write_text(serialize((MailboxSpec("New"),)))
    api = FakeAPI(snapshot(), ApplyResult(), snapshot())

    def edit_config(plan: Plan) -> None:
        path.write_text("# concurrent edit")

    with pytest.raises(SyncError, match="changed before"):
        synchronize(api, load(path), write=True, on_plan=edit_config)

    assert api.writes == 0


def test_detect_server_ignoring_update(tmp_path: Path) -> None:
    path = tmp_path / "mailboxes.toml"
    path.write_text(serialize((MailboxSpec("Renamed", id="one"),)))
    state = snapshot(mailbox())
    api = FakeAPI(
        state, ApplyResult(updated=frozenset({"one"})), replace(state, state="state2")
    )

    with pytest.raises(SyncError, match="did not converge"):
        synchronize(api, load(path))


def test_adoption_only_writes_id(tmp_path: Path) -> None:
    path = tmp_path / "mailboxes.toml"
    path.write_text(serialize((MailboxSpec("Receipts"),)))
    state = snapshot(mailbox())
    api = FakeAPI(state, ApplyResult(), state)
    synchronize(api, load(path), write=True)
    assert load(path).specs[0].id == "one"
    assert api.writes == 0


def test_inline_array_rejected_before_remote_mutation(tmp_path: Path) -> None:
    path = tmp_path / "mailboxes.toml"
    path.write_text('mailboxes = [{name = "New"}]\n')
    api = FakeAPI(snapshot(), ApplyResult(), snapshot())

    with pytest.raises(SyncError, match=r"Use \[\[mailboxes\]\]"):
        synchronize(api, load(path), write=True)

    assert api.writes == 0


def test_create_recovers_after_concurrent_edit_blocks_writeback(tmp_path: Path) -> None:
    path = tmp_path / "mailboxes.toml"
    path.write_text(serialize((MailboxSpec("Receipts"),)))
    edited = "# Concurrent edit\n" + path.read_text()

    class EditingAPI(FakeAPI):
        def apply(self, plan: Plan) -> ApplyResult:
            result = super().apply(plan)
            path.write_text(edited)
            return result

    api = EditingAPI(
        snapshot(), ApplyResult(bindings=(Binding(0, "one"),)), snapshot(mailbox())
    )

    with pytest.raises(SyncError, match="changed during"):
        synchronize(api, load(path), write=True)

    assert api.writes == 1
    assert path.read_text() == edited
    result = synchronize(api, load(path), write=True)
    assert result.config.specs[0].id == "one"
    assert path.read_text().startswith("# Concurrent edit\n")
    assert api.writes == 1


@pytest.mark.parametrize("approved", [(), ("one",), ("one", "two", "extra")])
def test_deletion_approvals_must_match_before_any_writes(
    tmp_path: Path, approved: tuple[str, ...]
) -> None:
    path = tmp_path / "mailboxes.toml"
    original = serialize((MailboxSpec("Adopt"), MailboxSpec("New")))
    path.write_text(original)
    state = snapshot(mailbox(), mailbox("two", "Card"), mailbox("third", "Adopt"))
    api = FakeAPI(state, ApplyResult(), state)
    with pytest.raises(SyncError, match="--delete"):
        synchronize(api, load(path), write=True, delete_ids=frozenset(approved))
    assert api.writes == 0
    assert path.read_text() == original


def test_allow_empty_still_requires_each_id(tmp_path: Path) -> None:
    path = tmp_path / "mailboxes.toml"
    path.write_text("mailboxes = []\n")
    ids = frozenset({"one", "two"})
    api = FakeAPI(
        snapshot(mailbox(), mailbox("two", "Card")),
        ApplyResult(deleted=ids),
        snapshot(),
    )
    with pytest.raises(SyncError, match="--delete"):
        synchronize(api, load(path), allow_empty=True)
    assert api.writes == 0
    synchronize(api, load(path), allow_empty=True, delete_ids=ids)
    assert api.writes == 1


def test_nested_writeback_and_move_converge(tmp_path: Path) -> None:
    path = tmp_path / "mailboxes.toml"
    path.write_text(
        serialize(
            (
                MailboxSpec("New", parent_id="one"),
                MailboxSpec("Card", id="card", parent_id="one"),
                MailboxSpec("Receipts", id="one"),
            )
        )
    )
    api = FakeAPI(
        snapshot(mailbox(), mailbox("card", "Card")),
        ApplyResult((Binding(0, "new"),), updated=frozenset({"card"})),
        snapshot(
            mailbox(),
            mailbox("card", "Card", parent_id="one"),
            mailbox("new", "New", parent_id="one"),
        ),
    )
    synchronize(api, load(path), write=True)
    assert load(path).specs[0] == MailboxSpec("New", id="new", parent_id="one")
    synchronize(api, load(path))
    assert api.writes == 1
