# Cigna claims
if allof(
  string :is "${service}" "cigna",
  header :contains "Subject" "your claim"
) {
  addflag "\\Seen";
  fileinto "INBOX.Cigna Claims";
}
