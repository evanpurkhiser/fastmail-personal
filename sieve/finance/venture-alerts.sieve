# Venture X virtual card creation alerts
if allof(
  address :is "From" "capitalone@notification.capitalone.com",
  string :is "${service}" "capitalone",
  header :contains "Subject" [
    "Hi there, your account has a new virtual card",
    "Authorized virtual card creation activity"
  ],
  not body :text :contains "Savor Credit Card"
) {
  addflag "\\Seen";
  fileinto "INBOX.01 Finance.Credit Card.Venture X.Virtual Cards";
}

# Capital One transaction alerts
if allof(
  address :is "From" "capitalone@notification.capitalone.com",
  string :is "${service}" "capitalone",
  header :contains "Subject" "A new transaction was charged to your account",
  not body :text :contains "Savor Credit Card"
) {
  addflag "\\Seen";
  fileinto "INBOX.01 Finance.Credit Card.Venture X.Transactions";
  stop;
}
