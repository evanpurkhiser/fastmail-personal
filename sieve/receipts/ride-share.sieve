# Uber ride receipts
if allof(
  address :is "From" "noreply@uber.com",
  header :contains "Subject" "trip with Uber"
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
  header :contains "Subject" "Your ride with",
  address :is "From" "no-reply@lyftmail.com"
) {
  addflag "\\Seen";
  fileinto "INBOX.02 Receipts.Ride Share.Lyft Ride";
}
