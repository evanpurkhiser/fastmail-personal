# Evan Purkhiser’s Fastmail configuration

My personal mail filters and labels, following the move from
[gmailctl-personal](https://github.com/evanpurkhiser/gmailctl-personal).

[mailboxes.toml](mailboxes.toml) defines the label hierarchy and sort order.
Fastmail manages retention. Under **05 Notifications**, GitHub Actions
expires after one day and One-Time Codes after two. Pinned messages are
exempt. Mail with another label survives when the expiring label is removed.

[fastmailctl](fastmailctl/) manages labels and Sieve rules together. From
the repository root, use `mise run status` and `mise run diff` to review
changes. See [the setup and deployment guide](CONTRIBUTING.md#reviewing-and-applying-changes)
before running `mise run apply`.

## How delivery works

Fastmail runs two managed Sieve sections around its built-in delivery logic.

1. The middle section sets private variables and labels flights. It archives
   routine sign-ins and trashes Apple sound alerts before calendar processing.
   Each early action checks for spam.
2. Fastmail handles thread flags, spam, Trash and calendar updates.
3. The bottom section runs the remaining filters. A plain `fileinto` cancels
   implicit Inbox delivery. Muted threads suppress notification requests.

In local Cyrus tests, Fastmail’s delivery logic filed muted mail into Archive
before the bottom section ran. That copy can outlive an expiring label.

See [CONTRIBUTING.md](CONTRIBUTING.md) for editing, local checks and
deployment guidance.
