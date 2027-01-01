# Chase completed transactions
if allof(
  string :is "${service}" "chase",
  header :contains "Subject" [
    "Your transfer is complete",
    "You received money with Zelle"
  ]
) {
  fileinto :copy "INBOX.01 Finance.Banking";
}
