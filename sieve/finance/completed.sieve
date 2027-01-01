# Chase completed transactions
if allof(
  string :is "${service}" "chase",
  address :is "From" "no.reply.alerts@chase.com",
  header :contains "Subject" [
    "Your transfer is complete",
    "You received money with Zelle"
  ]
) {
  fileinto :copy "INBOX.01 Finance.Banking";
}
