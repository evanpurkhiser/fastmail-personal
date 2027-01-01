# Fastmail marks label copies read while preserving Inbox flags.
if allof(not hasflag "\\Seen", not string :is "${skipinbox}" "Y") {
  set "restoreUnread" "Y";
  addflag "\\Seen";
}
