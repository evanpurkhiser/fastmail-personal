# Evan Purkhiser’s Fastmail configuration

My personal mail filters and labels, following the move from
[gmailctl-personal](https://github.com/evanpurkhiser/gmailctl-personal).

## Find a filter

| Mail | Rules |
| --- | --- |
| 01 Finance | [Banking](sieve/finance/banking.sieve), [completed transfers](sieve/finance/completed.sieve), [Venture alerts](sieve/finance/venture-alerts.sieve), [Capital One](sieve/finance/capital-one.sieve), [investments](sieve/finance/investments.sieve), [credit reports](sieve/finance/credit-reports.sieve) |
| 02 Receipts | [Purchases](sieve/receipts/purchases.sieve), [ride share](sieve/receipts/ride-share.sieve) |
| 03 Reservations | [Flights](sieve/flights.sieve), [restaurants, hotels and car rentals](sieve/reservations.sieve) |
| 04 Orders | [Confirmations, shipping and delivery](sieve/orders.sieve) |
| 05 Notifications | [GitHub Actions](sieve/notifications.sieve), [one-time codes](sieve/codes.sieve), [Apple alerts](sieve/apple-alerts.sieve) |
| Account security | [Routine sign-in notices](sieve/security.sieve) |
| Other labels | [Cigna](sieve/cigna-claims.sieve), [music](sieve/music.sieve), [software releases](sieve/software-releases.sieve), [USPS](sieve/usps-informed-delivery.sieve) |

## Editing filters

Write native Sieve in the relevant topic file. The `MIDDLE` and `BOTTOM`
lists in [the renderer](tools/render_sieve.py) set file order. Keep rules
that use `stop` ahead of the matches they should suppress.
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

[Service matching](sieve/service.sieve) captures the alias once. For example,
`string :is "${service}" "amazon"` matches the Amazon alias.
The first matching X-Delivered-To address takes precedence. If none matches
the service domain, the first matching To, Cc or Bcc address wins. Each
message selects one service, even if several aliases appear in the headers.

The one-time code rule shares a phrase pattern
between the subject and message body. Match whole words here because the
label expires automatically.

Flights and sign-in notices run first as ordinary Sieve. The flight rule
checks the message body for ambiguous confirmations. For example, Chase
Travel requires a flight mention and excludes hotel reservations.

## Local checks

```sh
prek run sieve-format --files $(find sieve -name '*.sieve')
python tools/test_render_sieve.py
uv run --script tools/format_sieve.py --check-render
python tools/render_sieve.py | less
```

The hook uses the pinned fastmail-sieve formatter and parser. Checks run
locally without Fastmail credentials. The first run downloads dependencies.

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

## Fastmail integration

Fastmail still runs the live filters. This checkout prepares two custom
sections for a future migration. The combined preview is for review only.

- `--section middle` sets private variables, copies flights and handles
  routine sign-ins and Apple sound alerts. Early archive and Trash actions
  stop before calendar processing. Each early action checks for spam.
- Fastmail handles thread flags, spam, Trash and calendar updates. Ordinary
  Inbox delivery remains implicit at the end of the saved wrapper.
- `--section bottom` runs native filters. A plain `fileinto` cancels implicit
  Inbox delivery. Muted threads suppress notification requests.

**Before enabling**, compare the regenerated wrapper with the saved behavior
after removing equivalent UI rules. In particular, Fastmail may already have
filed muted mail into Archive before the bottom runs. In local Cyrus tests
this left an extra Archive copy, which can outlive an expiring label.
Verify muted message retention before migration. Check that the wrapper
still supplies thread and spam state, required extensions and implicit
Inbox delivery. Keep a backup of the live script.

Test the assembled result in Fastmail with overlapping matches, muted threads,
spam, missing labels and both read and unread messages. Native address and
substring tests can differ from indexed search on display names, punctuation
and word boundaries. The local parser checks syntax only.

## Labels

The [mailbox sync tool](tools/fastmail-sync) manages names and optional sort
order. Parent IDs describe the hierarchy and guard against unexpected moves.
Fastmail manages retention. Under 05 Notifications, GitHub Actions expires
after one day and One-Time Codes after two. Pinned messages are exempt.
Another label keeps the message when the expiring label is removed.

Review the read-only plan before applying changes. Omitting a custom label
requests its deletion and may delete mail.

```sh
cd tools/fastmail-sync
uv sync --locked
uv run pytest -m 'not live'
uv run mailbox-sync plan --file ../../mailboxes.toml
```

The plan uses `FASTMAIL_API_TOKEN`. The manual apply workflow targets
mailboxes on main. Sieve deployment is separate.
