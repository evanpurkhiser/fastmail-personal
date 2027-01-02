import os
from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import cast
from uuid import uuid4

import pytest
from jmapc import Client
from jmapc.methods import MailboxSet, MailboxSetResponse

from fastmail_sync.errors import SyncError
from fastmail_sync.mailboxes.api import FastmailAPI
from fastmail_sync.mailboxes.config import load, serialize
from fastmail_sync.mailboxes.models import ApplyResult, Plan, Snapshot
from fastmail_sync.mailboxes.planner import diff, export, plan
from fastmail_sync.mailboxes.sync import synchronize

pytestmark = pytest.mark.live


@pytest.fixture
def live_api(request: pytest.FixtureRequest) -> Iterator[FastmailAPI]:
    try:
        client = cast(Client, request.getfixturevalue("authenticated_client"))
    except pytest.FixtureLookupError:
        if not request.config.getoption("--live"):
            pytest.skip("Use --live with FASTMAIL_API_TOKEN for remote tests.")

        token = os.environ.get("FASTMAIL_API_TOKEN")

        if not token:
            pytest.fail("FASTMAIL_API_TOKEN is required for --live.")

        api = FastmailAPI.from_token(token)
        del token

        try:
            yield api
        finally:
            api.close()

        return

    yield FastmailAPI(client)


@dataclass
class IsolatedAPI:
    """Expose only mailboxes created by this test to the destructive planner."""

    api: FastmailAPI
    ids: set[str] = field(default_factory=set)

    def check_batch_size(self, count: int) -> None:
        self.api.check_batch_size(count)

    def get(self) -> Snapshot:
        snapshot = self.api.get()
        return replace(
            snapshot, mailboxes=tuple(m for m in snapshot.mailboxes if m.id in self.ids)
        )

    def apply(self, changes: Plan) -> ApplyResult:
        assert all(m.id in self.ids for m in changes.deletes)
        assert all(u.id in self.ids for u in changes.updates)
        result = self.api.apply(changes)
        self.ids.update(b.id for b in result.bindings)
        return result

    def cleanup(self) -> None:
        remaining = self.get().mailboxes

        if not remaining:
            return

        # Unexpected mail in a test label must never be discarded by cleanup.
        assert all(m.total_emails == 0 for m in remaining)
        assert isinstance(self.api.client, Client)
        response = self.api.client.request(
            MailboxSet(
                destroy=[m.id for m in remaining],
                on_destroy_remove_emails=False,
            ),
            single_response=True,
        )
        assert isinstance(response, MailboxSetResponse)
        assert not response.not_destroyed
        assert not self.get().mailboxes


def test_live_create_export_rename_sort_writeback_and_delete(
    live_api: FastmailAPI, tmp_path: Path
) -> None:
    baseline = {(m.id, m.name, m.sort_order) for m in live_api.get().mailboxes}
    isolated = IsolatedAPI(live_api)
    name = "fastmail-sync-test-" + uuid4().hex[:12]
    path = tmp_path / "mailboxes.toml"
    path.write_text(
        f'# Keep this comment\n\n[[mailboxes]]\nname = "{name}"\nsortOrder = 123\n'
    )

    try:
        created = synchronize(isolated, load(path), write=True)
        assert len(created.result.bindings) == 1
        spec = load(path).specs[0]
        assert spec.id is not None
        assert path.read_text().startswith("# Keep this comment")
        assert not plan(isolated.get(), (spec,)).has_writes
        assert export(isolated.get()) == (spec,)

        renamed = replace(spec, name=name + "-renamed", sort_order=456)
        path.write_text(serialize((renamed,)))
        preview = diff(plan(isolated.get(), (renamed,)))
        assert "-sortOrder = 123" in preview
        assert "+sortOrder = 456" in preview
        stale = plan(isolated.get(), (replace(renamed, name=name + "-stale"),))
        synchronize(isolated, load(path), write=True)

        with pytest.raises(SyncError, match="stateMismatch"):
            isolated.apply(stale)

        assert isolated.get().mailboxes[0].name == renamed.name
        assert isolated.get().mailboxes[0].sort_order == 456

        # Simulate a successful create whose ID commit was lost.
        path.write_text(serialize((replace(renamed, id=None),)))
        recovered = synchronize(isolated, load(path), write=True)
        assert not recovered.plan.has_writes
        assert load(path).specs[0].id == spec.id

        path.write_text("mailboxes = []\n")
        deleted = synchronize(
            isolated, load(path), allow_empty=True, delete_ids=frozenset({spec.id})
        )
        assert deleted.result.deleted == frozenset({spec.id})
        assert not isolated.get().mailboxes
    finally:
        isolated.cleanup()

    assert {(m.id, m.name, m.sort_order) for m in live_api.get().mailboxes} == baseline
