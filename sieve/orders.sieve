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
