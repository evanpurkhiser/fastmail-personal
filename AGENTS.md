Read [CONTRIBUTING.md](CONTRIBUTING.md) before editing filters or preparing
a deployment. Preserve recipient checks, label IDs and stop behavior.
Run the offline tests, format Sieve and parse both rendered sections.

Keep changes local unless Evan requests publication. The repository is
public. Review personal aliases and account identifiers before publishing.
Keep private renders out of Git and logs.

Deploy only with Evan’s explicit permission.

Run `fastmail-auth status` first. Sign in only if the session is missing or expired.

Review both labels and Sieve with `mise run diff` before an authorized
`mise run apply`. Live tests create and delete remote mailboxes.
