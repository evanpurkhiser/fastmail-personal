## Fastmail sync

Manage custom Fastmail labels locally from `mailboxes.toml`. Keep an existing
label's ID when changing its name, parent or sort order. Omit the ID to
create a label.

```toml
[[mailboxes]]
name = "Receipts"
sortOrder = 10
id = "server-assigned-id"

[[mailboxes]]
name = "Coffee"
parentId = "server-assigned-id"
```

This creates Coffee under Receipts. Set `parentId` to an existing parent ID
to move a label. Omitting it puts the label at the top level. To add a new
parent and children, apply the parent first and use its assigned ID in the
next plan. The planner checks the final hierarchy for missing parents,
cycles and duplicate sibling names.

Omitting `sortOrder` leaves ordering unmanaged. An explicit `sortOrder = 0` resets
ordering to the server's zero value. File order is preserved and does not control
sidebar order.

### Commands

From the repository root, [review and apply labels and Sieve together](../../CONTRIBUTING.md#reviewing-and-applying-changes).

```sh
mise run status
mise run diff
mise run apply
```

These commands use one fastmail-sieve session. Each mailbox batch uses
JMAP `ifInState`. Apply verifies the new label hierarchy before updating
Sieve and defers deletions until the script has been verified.

### Using the Python API

From a script running in this project's environment, pass the repository
root to `Sync.connect`. The CLI uses the same plan and reports.

```python
from pathlib import Path

from fastmail_sync.report import format_reports
from fastmail_sync.sync import Sync

sync = Sync.connect(Path.cwd())
plan = sync.plan()
print(format_reports(plan.reports(), brief=False))
```

Use `brief=True` for status. Keep the plan in memory because it contains the
private script. Only the reports are intended for display. After review, call
`sync.apply(plan)` on the same connection. For approved deletions, pass the
exact set as `delete_ids=frozenset({"A", "B"})`.

Each domain builds its own plan and returns public `Report` values. The
[coordinator](src/fastmail_sync/sync.py) owns the ordering between domains.
Preview reports flag paths awaiting an ID even when the rule text already
matches.

### Mailbox-only operations

For a label export or independent mailbox maintenance during migration,
run `mailbox-sync` from this directory.

Use a Fastmail API token with Email read/write access. Set `FASTMAIL_API_TOKEN`
through your secret manager, or pass `--token-stdin` and redirect a secret source
into stdin. Tokens are never accepted as command-line arguments.

```sh
uv sync --locked
uv run mailbox-sync status --file ../../mailboxes.toml
uv run mailbox-sync plan --file ../../mailboxes.toml
uv run mailbox-sync apply --write --file ../../mailboxes.toml
```

Run `uv run mailbox-sync export` to print the current custom labels as TOML.
Compare this with the file before the first apply. The plan shows a unified
diff. Apply sends a single JMAP batch and fetches the resulting state to
check that it matches the configuration.

`--write` inserts assigned IDs into the original TOML while preserving comments,
formatting, and entry order. New or adopted mailboxes require this option. Writes
are atomic and reject concurrent file edits. Successful creation IDs are written
even when other operations in the batch fail. A rerun can adopt an ID-less entry
only when its parent, name and managed properties match one unclaimed mailbox.
Uncertain matches fail for manual review. This recovery cannot distinguish an
unrelated, identically configured mailbox from a prior successful creation.

### Deletion and concurrency

A custom label missing from the file appears as a proposed deletion. The plan
lists its ID and message count. **Deleting a label also deletes any message
left without another mailbox.** A message may appear in several label counts.
System mailboxes with a JMAP role are protected.

For each deletion you approve, pass `--delete ID` to apply. For example,
after reviewing a plan that removes only labels A and B, run

```sh
mise run apply -- --delete A --delete B
```

The approved IDs must match the entire deletion set. A mismatch stops the
whole apply before any file or server changes. An empty configuration also
requires `mailboxes = []` and `--allow-empty`.

Run one apply at a time. JMAP `ifInState` rejects stale plans. Batches can
partially succeed. The tool reports each failure and leaves retries to the
operator. The combined command checks the create/update and deletion
batches separately against the server limit before writing. It blocks
deletions when a Sieve destination depends on a variable.

### Development

Install the repository's pinned tooling and Git hooks from the repository root:

```sh
mise install
mise exec -- prek install
mise exec -- prek run --all-files
```

Prek runs Ruff, typo checks, file hygiene checks, and shell/workflow checks.
Development uses Python 3.15. CI runs the offline suite and type checks on
3.14 and 3.15. From `tools/fastmail-sync`, check the package and sibling
scripts together:

```sh
uv run --locked pytest -m "not live"
uv run --locked ty check --error-on-warning ..
uv run --locked ruff check ..
uv run --locked ruff format --check ..
```

Live integration tests require explicit opt-in and an API token:

```sh
uv run pytest tests/test_live.py --live --tb=no
```

They create temporary labels with random names, exercise create/rename/order/ID
writeback/recovery/delete, and verify existing mailbox metadata remains unchanged.
The destructive planner receives only test-owned mailboxes. Cleanup refuses to
delete a test mailbox containing messages. No message bodies are read or sent.

The package uses fastmail-sieve for the shared session, jmapc for JMAP
methods and tomlkit for TOML. jmapc is GPL-3.0 licensed.
