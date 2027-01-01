# Delete Apple “a sound was played” emails
if allof(
  not string :is "${spam}" "Y",
  address :is "From" "noreply@email.apple.com",
  string :is "${service}" "apple",
  header :contains "Subject" "A sound was played on"
) {
  addflag "\\Seen";
  fileinto :specialuse "\\Trash" "INBOX.Trash";
  stop;
}
