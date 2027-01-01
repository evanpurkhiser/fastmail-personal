# AppFolio rent payment confirmations
if allof(
  address :is "From" "donotreply@appfolio.com",
  string :is "${service}" "${rentAlias}",
  header :contains "Subject" "Clear Sky Initiatives - Online Payment Confirmation"
) {
  addflag "\\Seen";
  fileinto "INBOX.02 Receipts";
}

# DoorDash order receipts
if allof(
  address :is "From" "no-reply@doordash.com",
  string :is "${service}" "doordash",
  header :contains "Subject" "Order Confirmation",
  not header :contains "Subject" "New login"
) {
  addflag "\\Seen";
  fileinto "INBOX.02 Receipts.DoorDash";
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
  address :is "From" "no_reply@email.apple.com",
  header :contains "Subject" "Your receipt from Apple"
) {
  addflag "\\Seen";
  fileinto "INBOX.02 Receipts.Apple";
}

# Blackbird receipts
if allof(
  string :is "${service}" "blackbird",
  header :contains "Subject" "Your receipt from",
  address :is "From" "restaurants@blackbird.xyz"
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
  header :contains "Subject" "receipt",
  address :domain :matches "From" ["lunchmoney.app", "*.lunchmoney.app"]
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
