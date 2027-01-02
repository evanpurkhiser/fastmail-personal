# DoorDash delivery and pickup notices
if allof(
  string :is "${service}" "doordash",
  header :matches "Subject" [
    "Details of your no-contact delivery from *",
    "Your * pickup order is ready!"
  ]
) {
  fileinto :copy "INBOX.04 Orders.Food";
}

# Amazon shipping and delivery
if allof(
  string :is "${service}" "amazon",
  header :contains "Subject" ["Shipped", "Out for delivery", "Delivered"]
) {
  fileinto :copy "INBOX.04 Orders.Shipping";
}

# Amazon order confirmations
if allof(
  string :is "${service}" "amazon",
  header :contains "Subject" "Ordered"
) {
  fileinto :copy "INBOX.04 Orders.Confirmation";
}

# Amazon returns and refunds
if string :is "${service}" "amazon" {
  if header :matches "Subject" "Return request confirmed for *" {
    fileinto :copy "INBOX.04 Orders.Returns";
  } elsif header :matches "Subject" [
    "Dropoff confirmed for *",
    "Advance refund issued for *",
    "Refund issued for *"
  ] {
    addflag "\\Seen";
    fileinto "INBOX.04 Orders.Returns";
  }
}
