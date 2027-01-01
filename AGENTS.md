Keep changes local unless Evan requests publication or deployment.
The GitHub remote is public. Review personal aliases and account identifiers
before publishing any configuration.
Use native `${service}` and `${rentAlias}` variables in filters. Keep private
rendering local and out of logs.

Use the offline tests and Sieve renderer for local validation.
Check the mailbox plan before an authorized apply. The live tests create
and delete remote mailboxes.

List each Sieve file once in the renderer. Preserve recipient checks,
label IDs and stop behavior. Run the Sieve formatter and parse both rendered
sections after changes. Review the integration notes in README.md before
working on deployment.
