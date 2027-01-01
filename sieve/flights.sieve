# Flight confirmations
if allof(
  not string :is "${spam}" "Y",
  anyof(
    allof(
      address :is "From" "itinerary@resmail.flypeach.com",
      header :contains "Subject" "Your Peach Reservation"
    ),
    allof(
      address :is "From" "capitalone@capitalonebooking.com",
      header :is "Subject" "View your Capital One Travel Confirmation",
      body :text :contains "you board your flight"
    ),
    allof(
      address :domain :matches "From" ["alaskaair.com", "*.alaskaair.com"],
      header :contains "Subject" "your confirmation receipt"
    ),
    allof(
      address :domain :matches "From" ["united.com", "*.united.com"],
      header :contains "Subject" "eTicket Itinerary and Receipt for Confirmation"
    ),
    allof(
      address :domain :matches "From" ["delta.com", "*.delta.com"],
      header :contains "Subject" "your flight receipt - EVAN PURKHISER"
    ),
    allof(
      address :domain :matches "From" ["aa.com", "*.aa.com"],
      header :contains "Subject" ["Your trip confirmation", "E-Ticket Confirmation"]
    ),
    allof(
      address :domain :matches "From" ["southwest.com", "*.southwest.com"],
      header :contains "Subject" "You're going to"
    ),
    allof(
      address :domain :matches "From" ["spirit-airlines.com", "*.spirit-airlines.com"],
      header :contains "Subject" "Spirit Airlines Flight Confirmation"
    ),
    allof(
      address :domain :matches "From" ["jetblue.com", "*.jetblue.com"],
      header :contains "Subject" ["JetBlue booking confirmation", "Your JetBlue itinerary"]
    ),
    allof(
      address :domain :matches "From" ["flyfrontier.com", "*.flyfrontier.com"],
      header :contains "Subject" ["Reservation Confirmation", "Your Flight Confirmation"]
    ),
    allof(
      address :domain :matches "From" ["aircanada.ca", "*.aircanada.ca"],
      header :contains "Subject" "Booking Reference",
      body :text :contains "Booking Confirmation"
    ),
    allof(
      address :domain :matches "From" ["easyjet.com", "*.easyjet.com"],
      header :contains "Subject" "easyJet booking reference"
    ),
    allof(
      address :domain :matches "From" ["virginamerica.com", "*.virginamerica.com"],
      header :contains "Subject" "Virgin America Reservation"
    ),
    allof(
      address :domain :matches "From" ["austrian.com", "*.austrian.com"],
      header :contains "Subject" "Your booking to"
    ),
    allof(
      address :domain :matches "From" ["lot.com", "*.lot.com"],
      header :contains "Subject" "Booking confirmation for reservation"
    ),
    allof(
      address :domain :matches "From" ["chasetravel.com", "*.chasetravel.com", "chase.com", "*.chase.com"],
      header :contains "Subject" "Travel Reservation Center Trip ID",
      body :text :contains "Flight",
      not body :text :contains "Hotel Reservation"
    ),
    allof(
      address :is "From" "capitalone@capitalonebooking.com",
      header :contains "Subject" "View your flight details for your"
    ),
    allof(
      header :contains "From" "EVA AIRWAYS",
      header :contains "Subject" "EVA AIR ELECTRONIC TICKET-EMD RECEIPT",
      body :text :contains "ELECTRONIC TICKET RECEIPT"
    ),
    allof(
      address :domain :matches "From" ["flyscoot.com", "*.flyscoot.com"],
      header :contains "Subject" "Your Scoot booking confirmation"
    ),
    allof(
      address :domain :matches "From" ["gotogate.com", "*.gotogate.com"],
      header :contains "Subject" "Your trip is confirmed"
    ),
    allof(
      address :domain :matches "From" ["trip.com", "*.trip.com"],
      header :contains "Subject" "Flight Booking Confirmed"
    ),
    allof(
      address :domain :matches "From" ["flyporter.com", "*.flyporter.com"],
      header :contains "Subject" "Booking details:"
    ),
    allof(
      address :domain :matches "From" ["lionairthai.com", "*.lionairthai.com"],
      header :contains "Subject" "Thai Lion Air Reservation"
    )
  )
) {
  fileinto :copy "INBOX.03 Reservations.Flights";
}
