# GitHub Actions failures
if allof(
  address :is "From" "notifications@github.com",
  header :regex "Subject" "^\\[[^ ]+/[^ ]+\\] (PR )?[Rr]un failed:"
) {
  if not string :is "${threadstatus}" "muted" {
    addflag "$notify";
  }

  fileinto "INBOX.05 Notifications.GitHub Actions";
  stop;
}
