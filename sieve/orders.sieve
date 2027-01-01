# Amazon shipping and delivery
if allof(
  string :is "${service}" "amazon",
  anyof(
    allof(
      address :is "From" "shipment-tracking@amazon.com",
      header :contains "Subject" ["Shipped", "Out for delivery"]
    ),
    allof(
      address :is "From" "order-update@amazon.com",
      header :contains "Subject" "Delivered"
    )
  )
) {
  fileinto :copy "INBOX.04 Orders.Shipping";
}

# Amazon order confirmations
if allof(
  address :is "From" "auto-confirm@amazon.com",
  string :is "${service}" "amazon",
  header :contains "Subject" "Ordered"
) {
  fileinto :copy "INBOX.04 Orders.Confirmation";
}
