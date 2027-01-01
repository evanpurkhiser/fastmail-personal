# Experian monthly account statements
if allof(
  string :is "${service}" "experian",
  header :contains "Subject" "Your monthly account statement is here"
) {
  addflag "\\Seen";
  fileinto "INBOX.01 Finance.Credit Reports";
}
