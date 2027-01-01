# Bandcamp new release notifications
if allof(
  string :is "${service}" "bandcamp",
  header :contains "Subject" "New release"
) {
  fileinto "INBOX.Music";
}
