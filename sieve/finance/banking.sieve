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
  address :is "From" "no.reply.alerts@chase.com",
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
  anyof(
    allof(
      address :is "From" "no-reply@em.wealthfront.com",
      header :contains "Subject" [
        "Your Monthly Wealthfront Brokerage Statement",
        "Your Monthly Brokerage Statement"
      ]
    ),
    allof(
      address :is "From" "no-reply@wealthfrontmail.com",
      header :contains "Subject" "You earned interest"
    )
  )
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
