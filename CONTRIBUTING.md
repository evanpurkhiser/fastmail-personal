# Changing the Fastmail configuration

## Editing filters

Write native Sieve in the relevant topic file. The `MIDDLE` and `BOTTOM`
lists in [the renderer](tools/render_sieve.py) set file order. List each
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
python tools/test_render_sieve.py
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

## Preparing a Sieve migration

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

Run [mailbox sync](tools/fastmail-sync/README.md) locally with
`FASTMAIL_API_TOKEN` supplied by your secret manager. From the repository
root, review the counts and full diff before applying.

```sh
mise run status
mise run diff
mise run apply
```

**Removing a label from the file proposes deletion and can delete mail.**
Apply stops before writing unless you authorize each deletion by ID.
See [deletion and concurrency](tools/fastmail-sync/README.md#deletion-and-concurrency).

Apply writes assigned IDs back to the file. For a new parent, save its ID
before adding children. Update any affected Sieve paths, run the local checks
and commit the resulting configuration. These commands manage labels only.
