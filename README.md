# Evan Purkhiser’s Fastmail configuration

My personal mail filters and labels, following the move from
[gmailctl-personal](https://github.com/evanpurkhiser/gmailctl-personal).

[mailboxes.toml](mailboxes.toml) defines the label hierarchy and sort order.
Fastmail manages retention. Under **05 Notifications**, GitHub Actions
expires after one day and One-Time Codes after two. Pinned messages are
exempt. Mail with another label survives when the expiring label is removed.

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
