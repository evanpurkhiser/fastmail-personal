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

# Archive GitHub Copilot access renewals
if allof(
  string :is "${service}" "github",
  header :is "Subject" "Your GitHub Copilot access has been renewed"
) {
  addflag "\\Seen";
  fileinto :specialuse "\\Archive" "INBOX.Archive";
}

# Archive routine privacy and terms updates
if allof(
  header :contains "Subject" [
    "Privacy Policy",
    "Privacy Notice",
    "Privacy Statement",
    "Terms of Service",
    "Terms of Use"
  ],
  header :regex "Subject" "(^|[^[:alnum:]])(update[ds]?|updating|change[ds]?|changing)([^[:alnum:]]|$)",
  not header :contains "Subject" [
    "action required",
    "action needed",
    "required action",
    "accept",
    "consent required"
  ]
) {
  addflag "\\Seen";
  fileinto :specialuse "\\Archive" "INBOX.Archive";
}

# Archive The RealReal digests
if allof(
  string :is "${service}" "therealreal.store",
  header :is "Subject" "Here's the Latest"
) {
  addflag "\\Seen";
  fileinto :specialuse "\\Archive" "INBOX.Archive";
}
