# Venture X payment confirmations
if allof(
  address :is "From" "capitalone@notification.capitalone.com",
  string :is "${service}" "capitalone",
  header :contains "Subject" "We've received your payment",
  body :text :contains "Venture X Card"
) {
  addflag "\\Seen";
  fileinto "INBOX.01 Finance.Credit Card.Venture X";
}

# Savor payment confirmations
if allof(
  address :is "From" "capitalone@notification.capitalone.com",
  string :is "${service}" "capitalone",
  header :contains "Subject" "We've received your payment",
  body :text :contains "Savor Credit Card"
) {
  addflag "\\Seen";
  fileinto "INBOX.01 Finance.Credit Card.Savor";
}

# Savor card statements
if allof(
  address :is "From" "capitalone@notification.capitalone.com",
  string :is "${service}" "capitalone",
  header :contains "Subject" "Your Savor Credit Card statement is ready"
) {
  addflag "\\Seen";
  fileinto "INBOX.01 Finance.Credit Card.Savor";
}

# Savor credit notifications
if allof(
  address :is "From" "capitalone@notification.capitalone.com",
  string :is "${service}" "capitalone",
  header :contains "Subject" "You have a credit",
  body :text :contains "Savor Credit Card"
) {
  addflag "\\Seen";
  fileinto "INBOX.01 Finance.Credit Card.Savor";
}

# Savor virtual card creation alerts
if allof(
  address :is "From" "capitalone@notification.capitalone.com",
  string :is "${service}" "capitalone",
  header :contains "Subject" [
    "Hi there, your account has a new virtual card",
    "Authorized virtual card creation activity"
  ],
  body :text :contains "Savor Credit Card"
) {
  addflag "\\Seen";
  fileinto "INBOX.01 Finance.Credit Card.Savor.Virtual Cards";
}

# Savor transaction alerts
if allof(
  address :is "From" "capitalone@notification.capitalone.com",
  string :is "${service}" "capitalone",
  header :contains "Subject" "A new transaction was charged to your account",
  body :text :contains "Savor Credit Card"
) {
  addflag "\\Seen";
  fileinto "INBOX.01 Finance.Credit Card.Savor.Transactions";
  stop;
}

# Savor scheduled AutoPay alerts
if allof(
  address :is "From" "capitalone@notification.capitalone.com",
  string :is "${service}" "capitalone",
  header :contains "Subject" "Your AutoPay payment is scheduled",
  body :text :contains "Savor Credit Card"
) {
  addflag "\\Seen";
  fileinto "INBOX.01 Finance.Credit Card.Savor";
}

# Capital One scheduled AutoPay alerts
if allof(
  string :is "${service}" "capitalone",
  header :contains "Subject" "Your AutoPay payment is scheduled",
  not body :text :contains "Savor Credit Card"
) {
  addflag "\\Seen";
  fileinto "INBOX.01 Finance.Credit Card.Venture X";
}

# Capital One credit notifications
if allof(
  string :is "${service}" "capitalone",
  header :contains "Subject" "You have a credit",
  not body :text :contains "Savor Credit Card"
) {
  addflag "\\Seen";
  fileinto "INBOX.01 Finance.Credit Card.Venture X";
}

# Venture X card statements
if allof(
  string :is "${service}" "capitalone",
  header :contains "Subject" "Your Venture X Card statement is ready"
) {
  addflag "\\Seen";
  fileinto "INBOX.01 Finance.Credit Card.Venture X";
}
