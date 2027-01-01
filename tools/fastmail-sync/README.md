## Fastmail mailbox sync

Manage custom mailbox names and optional ordering from TOML. Mailbox IDs
identify existing labels; entries without IDs create top-level labels. Existing
mailboxes retain their parent, subscriptions, and other settings.

```toml
[[mailboxes]]
name = "Receipts"
sortOrder = 10
id = "server-assigned-id"

[[mailboxes]]
name = "Newsletters"
```

An existing label can specify `parentId` to check its parent during planning.
Export includes this field for nested labels. A mismatch stops the plan.

Omitting `sortOrder` leaves ordering unmanaged. An explicit `sortOrder = 0` resets
ordering to the server's zero value. File order is preserved and does not control
sidebar order.

### API access

Use a Fastmail API token with Email read/write access. Set `FASTMAIL_API_TOKEN`
through your secret manager, or pass `--token-stdin` and redirect a secret source
into stdin. Tokens are never accepted as command-line arguments.

### Commands

Run from this directory with Python 3.14 and uv:

```sh
uv sync --locked
uv run mailbox-sync export > ../../mailboxes.toml
uv run mailbox-sync plan --file ../../mailboxes.toml
uv run mailbox-sync apply --write --file ../../mailboxes.toml
```

Export creates canonical TOML for custom mailboxes. The plan compares the managed
properties of current and desired state through the same serializer, producing a
unified diff. The apply command sends structured JMAP changes, then fetches current
state again to verify convergence. Plan never mutates the server or the file.

`--write` inserts assigned IDs into the original TOML while preserving comments,
formatting, and entry order. New or adopted mailboxes require this option. Writes
are atomic and reject concurrent file edits. Successful creation IDs are written
even when other operations in the batch fail. A rerun can adopt an ID-less entry
only when its name and managed properties match one unclaimed top-level mailbox.
Uncertain matches fail for manual review. This recovery cannot distinguish an
unrelated, identically configured mailbox from a prior successful creation.

### Deletion and concurrency

The file is authoritative for custom mailboxes in the token's primary mail
account. Removing an entry deletes its mailbox. System mailboxes (those with a
JMAP role) are protected and excluded from export and deletion. Start with export
so existing custom mailboxes are represented before applying.

Deleting a mailbox removes that label from its messages. Messages with no remaining
mailbox are deleted. Plans show message membership counts for each deletion;
these are not counts of unique messages that will be deleted. To deliberately
remove every custom mailbox, use `mailboxes = []` and `--allow-empty`.

JMAP `ifInState` rejects stale plans. Batches can partially succeed; the tool reports
each failed operation and does not automatically retry. Plans exceeding the
server's single-batch limit are rejected. Keep one deployment running at a time.
The CLI detects file changes but is not a distributed lock.

Pushes to `main` run a serialized GitHub Actions deployment. The workflow posts the
planned diff as a commit comment, applies it with `--write`, and commits newly
assigned mailbox IDs back to `main`. Configure `FASTMAIL_API_TOKEN` as a repository
Actions secret. Pull requests run validation without access to the token.

### Development

Install the repository's pinned tooling and Git hooks from the repository root:

```sh
mise install
mise exec -- prek install
mise exec -- prek run --all-files
```

Prek runs Ruff, typo checks, file hygiene checks, and shell/workflow checks.
Run the Python tests and type checks from `tools/fastmail-sync`:

```sh
uv run pytest
uv run mypy src tests
uv run ruff check .
uv run ruff format --check .
```

Live integration tests require explicit opt-in and an API token:

```sh
uv run pytest tests/test_live.py --live --tb=no
```

They create temporary labels with random names, exercise create/rename/order/ID
writeback/recovery/delete, and verify existing mailbox metadata remains unchanged.
The destructive planner receives only test-owned mailboxes. Cleanup refuses to
delete a test mailbox containing messages. No message bodies are read or sent.

The package uses jmapc for session discovery and JMAP methods, a small dataclass
adapter for Fastmail response fields, and tomlkit for TOML. jmapc is GPL-3.0 licensed.
