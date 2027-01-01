# USPS Daily Digest
if allof(
  string :is "${service}" "usps",
  header :contains "Subject" "Daily Digest"
) {
  addflag "\\Seen";
  fileinto "INBOX.USPS Informed Delivery";
}
