# Booking.com hotel confirmations and payment updates
if allof(
  string :is "${service}" "booking",
  header :contains "Subject" [
    "Your booking is confirmed",
    "here's a payment update from"
  ]
) {
  fileinto :copy "INBOX.03 Reservations.Hotels";
}

# Hertz car rental confirmations
if allof(
  string :is "${service}" "hertz",
  header :contains "Subject" "thanks for booking"
) {
  fileinto :copy "INBOX.03 Reservations.Car Rentals";
}

# Restaurant reservations
if anyof(
  allof(
    string :is "${service}" "opentable",
    header :matches "Subject" "Your reservation confirmation for *"
  ),
  allof(
    string :is "${service}" "inline",
    header :matches "Subject" "You have made a booking for a party of *"
  ),
  allof(
    address :is "From" "noreply@tabelog.com",
    header :contains "Subject" "[Reservation Confirmed]"
  ),
  allof(
    address :is "From" "no-reply@tablecheck.com",
    header :contains "Subject" "Reservation booked at"
  ),
  allof(
    address :is "From" "noreply@toreta.info",
    header :contains "Subject" "Your completed web reservation"
  ),
  allof(
    address :is "From" "reserve@retty.me",
    header :contains "Subject" "Retty Reservation"
  ),
  allof(
    address :is "From" "noreply@resy.com",
    header :contains "Subject" "Your reservation at"
  )
) {
  fileinto :copy "INBOX.03 Reservations.Restaurants";
}

# Solidcore class reservations
if allof(
  address :is "From" "Business847299@mindbodyonline.com",
  string :is "${service}" "mindbody"
) {
  if header :contains "Subject" "you’re CONFIRMED." {
    addflag "\\Seen";
    fileinto "INBOX.03 Reservations.Fitness";
  } elsif header :matches "Subject" "Don’t forget! You’ve got *" {
    fileinto :copy "INBOX.03 Reservations.Fitness";
  }
}
