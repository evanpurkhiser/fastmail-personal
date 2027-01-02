# Changing the Fastmail configuration

## Editing filters

Write native Sieve in the relevant topic file. The `MIDDLE` and `BOTTOM`
lists in [the renderer](fastmailctl/src/fastmailctl/sieve/renderer.py) set file order.
List each file once. Keep rules that use `stop` ahead of the matches they
should suppress.

For example, a restaurant booking gets a label and stays in the Inbox.

```sieve
# Dinner reservations
if allof(
  string :is "${service}" "restaurant",
  header :matches "Subject" "Reservation confirmed for *"
) {
  fileinto :copy "INBOX.03 Reservations.Restaurants";
}
```

Use an existing path in [mailboxes.toml](mailboxes.toml). The renderer
resolves each path to its stable ID. A plain `fileinto` skips the Inbox.
A `:copy` preserves Inbox delivery unless a different match skips it.
Put Inbox copies between `copies/start` and `copies/end`. These preserve
the Inbox read state while marking the label copies read. Keep `stop`
outside that group.

### Matching service aliases

For a dedicated alias, match `${service}` and the subject. Add a sender
check when several businesses share an alias, as Solidcore and other
studios do on Mindbody. Match the sender directly when the recipient
varies, as it does for GitHub Actions notifications.

[Service matching](sieve/service.sieve) captures the alias once. For example,
`string :is "${service}" "amazon"` matches the Amazon alias.
The first matching X-Delivered-To address takes precedence. If none matches
the service domain, the first matching To, Cc or Bcc address wins. Each
message selects one service, even if several aliases appear in the headers.

### Matching subjects

Choose the simplest test that covers the expected subject variants.

- Use `:is` for a fixed subject such as `Here's the Latest`.
- Use `:matches` for a fixed prefix with a variable ending, as in
  `"Reservation confirmed for *"`.
- Use `:contains` for a phrase that can appear anywhere in the subject.
- Use `:regex` for word boundaries or more complex patterns.

List equivalent phrases within a single test, as in
`header :contains "Subject" ["trip with Uber", "電子發票開立通知"]`.
Keep distinct notifications in separate rules even when they share a
destination and read state.

Before changing a matcher, check historical subjects for both intended
matches and nearby cases that should stay visible.

### Flight confirmations

The [flight rule](sieve/flights.sieve) checks the body when a confirmation
could cover several types of travel. For example, Chase Travel requires a
flight mention and excludes hotel reservations.

### One-time codes

The [one-time code rule](sieve/codes.sieve) shares a phrase pattern between
the subject and message body. Match whole words because the label expires
automatically.

## Local checks

Run these commands from the repository root. The Python package and tests
live in `fastmailctl/`. CI runs the offline suite and type checks on
Python 3.14 and 3.15.

```sh
mise install
mise exec -- prek install
mise exec -- prek run --all-files
uv run --locked --directory fastmailctl pytest -m "not live"
uv run --locked --directory fastmailctl ty check --error-on-warning
```

These checks run without Fastmail credentials. `prek run --all-files`
formats and parses all Sieve files. The tests assemble both managed
sections and check syntax, rule order and mailbox IDs.

## Private variables

Supply these values through a secret manager or an ignored `mise.local.toml`.
The renderer sets both variables in memory at the start of the middle
section.

| Sieve variable | Environment variable |
| --- | --- |
| `${host}` | `SERVICE_EMAIL_HOST` |
| `${rentAlias}` | `RENT_EMAIL_ALIAS` (local part only) |

Keep private output out of Git and CI logs.

## Reviewing and applying changes

Install [fastmail-auth](https://github.com/evanpurkhiser/fastmail-auth#install)
and check the saved session first.

```sh
fastmail-auth status
```

Check the account name. The IDs in `mailboxes.toml` are account-specific.
Reuse a valid session for both labels and rules. Run `fastmail-auth login`
only if the session is missing or expired.

Set the [private variables](#private-variables) and preview changes from
the repository root. Both commands are read-only.

```sh
export FASTMAIL_SIEVE_CREDENTIAL_COMMAND="fastmail-auth credentials"
mise run status
mise run diff
```

Status summarizes mailbox changes and each Sieve section. The diff masks
both private assignments and hides a section if it cannot isolate them safely.

Review both labels and rules before applying. This command builds a fresh
plan and writes changes without prompting.

```sh
mise run apply
```

Apply validates the assembled script with Fastmail, creates or moves labels
and saves assigned IDs to `mailboxes.toml`. A new destination appears by
path in the preview. Apply binds its ID and validates the final script before
writing. It checks for concurrent Sieve edits, verifies the resulting script,
then removes approved labels. Run one apply at a time. The writes are separate,
so review a fresh diff after any failure.

### Managed sections

Keep the fastmail-sieve start and end markers on standalone, top-level
lines in the middle and bottom sections. Only the text between each pair
is managed. If markers are missing, diff previews the proposed section
and apply stops before writing.

Before installing markers on a new account, back up the script and UI
rules. Check that equivalent rules run only once and that Fastmail still
supplies thread and spam state, required extensions and implicit Inbox
delivery. Review the [muted Archive copy](README.md#how-delivery-works)
for expiring labels.

Test the assembled result in Fastmail with overlapping matches, muted threads,
spam, missing labels and both read and unread messages. Native address and
substring tests can differ from indexed search on display names, punctuation
and word boundaries. The local parser checks syntax only.

## Changing labels

Keep a label’s ID when changing its name, parent or sort order in
[mailboxes.toml](mailboxes.toml). Omit the ID to create a label.
Update affected Sieve paths in the same change.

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

Commit the resulting configuration, including newly assigned IDs.

### Deletion and concurrency

A custom label missing from the file appears as a proposed deletion. The plan
lists its ID and message count. **Deleting a label also deletes any message
left without another mailbox.** A message may appear in several label counts.
System mailboxes with a JMAP role are protected.

Pass `--delete ID` for each approved deletion. For a plan that removes
labels A and B, run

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

### Mailbox-only operations

Skip this section when using the combined `mise` tasks. For exports or
independent label maintenance, supply a Fastmail API token with Email
read/write access through `FASTMAIL_API_TOKEN` or `--token-stdin`.

```sh
uv run --locked --project fastmailctl fastmailctl mailboxes export
uv run --locked --project fastmailctl fastmailctl mailboxes status
uv run --locked --project fastmailctl fastmailctl mailboxes plan
```

Compare the export with `mailboxes.toml` before the first mailbox-only apply.
Review the plan and check Sieve references before deleting a label.

```sh
uv run --locked --project fastmailctl fastmailctl mailboxes apply --write
```

Mailbox-only apply sends one JMAP batch and verifies the result.
`--write` inserts assigned IDs into the original TOML while preserving comments,
formatting, and entry order. New or adopted mailboxes require this option. Writes
are atomic and reject concurrent file edits. Successful creation IDs are written
even when other operations in the batch fail. A rerun can adopt an ID-less entry
only when its parent, name and managed properties match one unclaimed mailbox.
Uncertain matches fail for manual review. This recovery cannot distinguish an
unrelated, identically configured mailbox from a prior successful creation.

## Using the Python API

The package uses fastmail-sieve for the shared session, jmapc for JMAP
methods and tomlkit for TOML. jmapc is GPL-3.0 licensed.

Run scripts from the repository root with `uv run --project fastmailctl`
and pass the root to `Controller.connect`. The CLI uses the same plan and reports.

```python
from pathlib import Path

from fastmailctl import Controller
from fastmailctl.report import format_reports

client = Controller.connect(Path.cwd())
plan = client.plan()
print(format_reports(plan.reports(), brief=False))
```

Use `brief=True` for status. Keep the plan in memory because it contains the
private script. Only the reports are intended for display. After review, call
`client.apply(plan)` on the same connection. For approved deletions, pass the
exact set as `delete_ids=frozenset({"A", "B"})`.

Each domain builds its own plan and returns public `Report` values. The
[coordinator](fastmailctl/src/fastmailctl/controller.py) orders their changes.
Preview reports flag paths awaiting an ID even when the rule text already
matches.

## Live integration tests

To test mailbox changes against Fastmail, set `FASTMAIL_API_TOKEN` and run

```sh
uv run --locked --directory fastmailctl pytest tests/test_live.py --live --tb=no
```

The tests create temporary labels with random names, exercise create/rename/order/ID
writeback/recovery/delete, and verify existing mailbox metadata remains unchanged.
The destructive planner receives only test-owned mailboxes. Cleanup refuses to
delete a test mailbox containing messages. No message bodies are read or sent.
