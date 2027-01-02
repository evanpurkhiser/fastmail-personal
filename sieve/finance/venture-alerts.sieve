# Let one-time codes match before a Venture X transaction stops rule processing.
if string :is "${capitalOneCard}" "Venture X" {
  if header :contains "Subject" [
    "Hi there, your account has a new virtual card",
    "Authorized virtual card creation activity"
  ] {
    addflag "\\Seen";
    fileinto "INBOX.01 Finance.Credit Card.Venture X.Virtual Cards";
  }

  if header :contains "Subject" "A new transaction was charged to your account" {
    addflag "\\Seen";
    fileinto "INBOX.01 Finance.Credit Card.Venture X.Transactions";
    stop;
  }
}
