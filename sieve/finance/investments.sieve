# Schwab electronic statements
if allof(
  string :is "${service}" "schwab",
  header :contains "Subject" "eStatement"
) {
  addflag "\\Seen";
  fileinto "INBOX.01 Finance.Schwab";
}

# Carta Sentry option vesting notifications
if allof(
  string :is "${service}" "carta",
  header :contains "Subject" "You have newly vested Functional Software, Inc, DBA Sentry options"
) {
  addflag "\\Seen";
  fileinto "INBOX.01 Finance.Carta Notifications";
}

# Schwab proxy voting notices
if allof(
  address :domain :matches "From" ["proxyvote.com", "*.proxyvote.com"],
  string :is "${service}" "schwab"
) {
  addflag "\\Seen";
  fileinto "INBOX.01 Finance.Schwab";
}

# Schwab trade confirmations
if allof(
  string :is "${service}" "schwab",
  header :contains "Subject" "Schwab eConfirms"
) {
  addflag "\\Seen";
  fileinto "INBOX.01 Finance.Schwab";
}
