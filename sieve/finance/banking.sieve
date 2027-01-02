# Archive Venmo transaction history
if allof(
  address :is "From" "venmo@venmo.com",
  allof(
    header :contains "Subject" "transaction",
    header :contains "Subject" "history"
  )
) {
  addflag "\\Seen";
  fileinto :specialuse "\\Archive" "INBOX.Archive";
}

# Chase statements and scheduled payments
if allof(
  string :is "${service}" "chase",
  header :contains "Subject" [
    "Your credit card statement is available",
    "Your latest statement is now available",
    "automatic payment is scheduled"
  ]
) {
  addflag "\\Seen";
  fileinto "INBOX.01 Finance.Banking";
}

# Wealthfront statements and interest
if allof(
  string :is "${service}" "wealthfront",
  header :contains "Subject" [
    "Your Monthly Wealthfront Brokerage Statement",
    "Your Monthly Brokerage Statement",
    "You earned interest"
  ]
) {
  addflag "\\Seen";
  fileinto "INBOX.01 Finance.Banking";
}

# PayPal account statement notifications
if allof(
  string :is "${service}" "paypal",
  header :contains "Subject" "account statement is available."
) {
  addflag "\\Seen";
  fileinto "INBOX.01 Finance.Banking";
}

# The RealReal commission statements
if allof(
  string :is "${service}" "therealreal.store",
  header :matches "Subject" "*, your monthly commission statement"
) {
  addflag "\\Seen";
  fileinto "INBOX.01 Finance.Banking";
}
