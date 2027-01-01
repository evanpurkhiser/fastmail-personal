# npm package publish confirmations
if allof(
  address :is "From" "support@npmjs.com",
  allof(
    header :contains "Subject" "Successfully",
    header :contains "Subject" "published"
  )
) {
  addflag "\\Seen";
  fileinto "INBOX.Software Releases";
}

# crates.io package publish confirmations
if allof(
  address :is "From" "noreply@crates.io",
  allof(
    header :contains "Subject" "Successfully",
    header :contains "Subject" "published"
  )
) {
  addflag "\\Seen";
  fileinto "INBOX.Software Releases";
}
