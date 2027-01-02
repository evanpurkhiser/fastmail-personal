# Changing the Fastmail configuration

## Editing filters

Write native Sieve in the relevant topic file. The `MIDDLE` and `BOTTOM`
lists in [the renderer](tools/fastmail-sync/src/fastmail_sync/sieve/renderer.py) set file order. List each
file once. Keep rules that use `stop` ahead of the matches they should
suppress.

For example, a restaurant booking gets a label and stays in the Inbox.

```sieve
# Dinner reservations
if allof(
  address :is "From" "bookings@example.com",
  header :contains "Subject" "Reservation confirmed"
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

[Service matching](sieve/service.sieve) captures the alias once. For example,
`string :is "${service}" "amazon"` matches the Amazon alias.
The first matching X-Delivered-To address takes precedence. If none matches
the service domain, the first matching To, Cc or Bcc address wins. Each
message selects one service, even if several aliases appear in the headers.

### Flight confirmations

The [flight rule](sieve/flights.sieve) checks the body when a confirmation
could cover several types of travel. For example, Chase Travel requires a
flight mention and excludes hotel reservations.

### One-time codes

The [one-time code rule](sieve/codes.sieve) shares a phrase pattern between
the subject and message body. Match whole words because the label expires
automatically.

## Local checks

```sh
prek run sieve-format --files $(find sieve -name '*.sieve')
uv run --locked --project tools/fastmail-sync python tools/test_render_sieve.py
uv run --script tools/format_sieve.py --check-render
python tools/render_sieve.py | less
```

The hook uses the pinned fastmail-sieve formatter and parser. Checks run
locally without Fastmail credentials. The first run downloads dependencies.

## Private variables

The renderer generates native Sieve variables at the start of the middle
section. Normal previews use example values. Use `--private` with these
environment variables from a secret manager or an ignored `mise.local.toml`.

| Sieve variable | Environment variable |
| --- | --- |
| `${host}` | `SERVICE_EMAIL_HOST` |
| `${rentAlias}` | `RENT_EMAIL_ALIAS` (local part only) |

Use `python tools/render_sieve.py --section vars` to inspect just the
preamble. To save a private copy locally, run the following from the repo root.

```sh
(umask 077 && python tools/render_sieve.py --section vars --private > vars.sieve)
```

The renderer generates the preamble in memory on every run. The ignored
`vars.sieve` file is an optional export.

Keep private output out of Git and CI logs.

## Reviewing and applying changes

Run these from the repository root. Supply the [private variables](#private-variables)
and a fastmail-sieve session locally. For example, with the credential helper
installed and configured, run

```sh
export FASTMAIL_SIEVE_CREDENTIAL_COMMAND="fastmail-auth credentials"
mise run status
mise run diff
mise run apply
```

Both labels and rules use the same session. Status summarizes mailbox changes
and each Sieve section. Diff shows the proposed labels and managed rules,
masking the two private assignments. If the parser cannot isolate private values
confidently, the report hides the section’s diff. Both commands are read-only.

Apply validates the assembled script with Fastmail, creates or moves labels
and saves assigned IDs to `mailboxes.toml`. A new destination appears by
path in the preview. Apply binds its ID and validates the final script before
writing. It checks for concurrent Sieve edits, verifies the resulting script,
then removes approved labels. Run one apply at a time. The writes are separate,
so review a fresh diff after any failure.

## Preparing a Sieve migration

The middle and bottom sections each need a pair of fastmail-sieve markers
as standalone, top-level line comments.
Until then, diff previews the proposed contents of each missing section and
apply stops before any writes. Treat installing markers as a migration.
The top section, UI rules and text outside the markers stay under Fastmail
or manual control.

Back up the live script. Render the two sections separately with
`--section middle` and `--section bottom`. Use the combined preview for
review only.

Compare the generated Fastmail script with the backup before enabling
changes. Check that equivalent UI rules run only once and that Fastmail
still supplies thread and spam state, required extensions and implicit
Inbox delivery. Resolve the [muted Archive copy](README.md#how-delivery-works)
before migrating expiring labels.

Test the assembled result in Fastmail with overlapping matches, muted threads,
spam, missing labels and both read and unread messages. Native address and
substring tests can differ from indexed search on display names, punctuation
and word boundaries. The local parser checks syntax only.

## Changing labels

Edit [mailboxes.toml](mailboxes.toml). Keep the label's ID when renaming or
moving it. Set `parentId` to nest it under an existing label. Omitting
`parentId` places it at the top level.

Update affected Sieve paths in the same change. For a new parent, save
its assigned ID before adding children. Run the [combined commands](#reviewing-and-applying-changes)
and commit the resulting configuration, including new IDs.

**Removing a label from the file proposes deletion and can delete mail.**
Apply stops before writing unless you authorize each deletion by ID.
See [deletion and concurrency](tools/fastmail-sync/README.md#deletion-and-concurrency).
