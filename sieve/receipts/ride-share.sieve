# Uber ride receipts
if anyof(
  allof(
    address :is "From" "noreply@uber.com",
    header :contains "Subject" "trip with Uber"
  ),
  allof(
    string :is "${service}" "uber",
    address :is "From" "noreply@uberegui.com",
    header :contains "Subject" "電子發票開立通知"
  )
) {
  addflag "\\Seen";
  fileinto "INBOX.02 Receipts.Ride Share.Uber Ride";
}

# Lyft bike ride receipts
if allof(
  address :is "From" "no-reply@lyftmail.com",
  header :contains "Subject" "Your Lyft Bike ride"
) {
  addflag "\\Seen";
  fileinto "INBOX.02 Receipts.Ride Share.Lyft Bike";
}

# Lyft car ride receipts
if allof(
  string :is "${service}" "lyft",
  header :contains "Subject" "Your ride with"
) {
  addflag "\\Seen";
  fileinto "INBOX.02 Receipts.Ride Share.Lyft Ride";
}
