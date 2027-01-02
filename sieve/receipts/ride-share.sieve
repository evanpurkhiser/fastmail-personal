# Uber ride receipts
if allof(
  string :is "${service}" "uber",
  header :contains "Subject" ["trip with Uber", "電子發票開立通知"]
) {
  addflag "\\Seen";
  fileinto "INBOX.02 Receipts.Ride Share.Uber Ride";
}

# Lyft bike ride receipts
if allof(
  string :is "${service}" "lyft",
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
