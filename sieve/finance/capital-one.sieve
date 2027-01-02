set "capitalOneCard" "";
if string :is "${service}" "capitalone" {
  if body :text :contains "Savor Credit Card" {
    set "capitalOneCard" "Savor";
  } elsif body :text :contains "Venture X Card" {
    set "capitalOneCard" "Venture X";
  }

  # Statements identify the card in the subject.
  if header :contains "Subject" "Your Savor Credit Card statement is ready" {
    addflag "\\Seen";
    fileinto "INBOX.01 Finance.Credit Card.Savor";
  }

  if header :contains "Subject" "Your Venture X Card statement is ready" {
    addflag "\\Seen";
    fileinto "INBOX.01 Finance.Credit Card.Venture X";
  }
}

if string :is "${capitalOneCard}" "Savor" {
  if header :contains "Subject" "We've received your payment" {
    addflag "\\Seen";
    fileinto "INBOX.01 Finance.Credit Card.Savor";
  }

  if header :contains "Subject" "You have a credit" {
    addflag "\\Seen";
    fileinto "INBOX.01 Finance.Credit Card.Savor";
  }

  if header :contains "Subject" [
    "Hi there, your account has a new virtual card",
    "Authorized virtual card creation activity"
  ] {
    addflag "\\Seen";
    fileinto "INBOX.01 Finance.Credit Card.Savor.Virtual Cards";
  }

  if header :contains "Subject" "A new transaction was charged to your account" {
    addflag "\\Seen";
    fileinto "INBOX.01 Finance.Credit Card.Savor.Transactions";
    stop;
  }

  if header :contains "Subject" "Your AutoPay payment is scheduled" {
    addflag "\\Seen";
    fileinto "INBOX.01 Finance.Credit Card.Savor";
  }
}

if string :is "${capitalOneCard}" "Venture X" {
  if header :contains "Subject" "We've received your payment" {
    addflag "\\Seen";
    fileinto "INBOX.01 Finance.Credit Card.Venture X";
  }

  if header :contains "Subject" "You have a credit" {
    addflag "\\Seen";
    fileinto "INBOX.01 Finance.Credit Card.Venture X";
  }

  if header :contains "Subject" "Your AutoPay payment is scheduled" {
    addflag "\\Seen";
    fileinto "INBOX.01 Finance.Credit Card.Venture X";
  }
}
