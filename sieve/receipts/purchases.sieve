# AppFolio rent payment confirmations
if allof(
  string :is "${service}" "${rentAlias}",
  header :contains "Subject" "Clear Sky Initiatives - Online Payment Confirmation"
) {
  addflag "\\Seen";
  fileinto "INBOX.02 Receipts";
}

# DoorDash order receipts
if allof(
  string :is "${service}" "doordash",
  header :contains "Subject" "Order Confirmation",
  not header :contains "Subject" "New login"
) {
  addflag "\\Seen";
  fileinto "INBOX.02 Receipts.DoorDash";
  fileinto "INBOX.04 Orders.Food";
}

# Uber Eats order receipts
if allof(
  string :is "${service}" "uber",
  header :matches "Subject" "* order with Uber Eats"
) {
  addflag "\\Seen";
  fileinto "INBOX.02 Receipts";
  fileinto "INBOX.04 Orders.Food";
}

# Clover receipts
if allof(
  address :is "From" "app@clover.com",
  header :contains "Subject" "Your receipt from"
) {
  addflag "\\Seen";
  fileinto "INBOX.02 Receipts";
}

# Apple receipts
if allof(
  string :is "${service}" "apple",
  header :contains "Subject" "Your receipt from Apple"
) {
  addflag "\\Seen";
  fileinto "INBOX.02 Receipts.Apple";
}

# Blackbird receipts
if allof(
  string :is "${service}" "blackbird",
  header :contains "Subject" "Your receipt from"
) {
  addflag "\\Seen";
  fileinto "INBOX.02 Receipts";
  stop;
}

# Toast receipts
if allof(
  string :is "${service}" "toast",
  header :contains "Subject" "receipt"
) {
  addflag "\\Seen";
  fileinto "INBOX.02 Receipts";
}

# Lunch Money receipts
if allof(
  string :is "${service}" "lunchmoney",
  header :contains "Subject" "receipt"
) {
  addflag "\\Seen";
  fileinto "INBOX.02 Receipts";
}

# Square receipts
if allof(
  address :domain :matches "From" ["messaging.squareup.com", "*.messaging.squareup.com"],
  anyof(
    allof(
      string :is "${service}" "square",
      header :contains "Subject" "Receipt from"
    ),
    allof(
      address :is "From" "messenger@messaging.squareup.com",
      header :contains "Subject" "Your order from"
    )
  )
) {
  addflag "\\Seen";
  fileinto "INBOX.02 Receipts.Square";
}
