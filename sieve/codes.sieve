# One-time sign-in and verification codes
set "codePhrase" "(^|[^[:alnum:]])(one time (pass)?code|Steam Guard code|sign-in code|verification code|login code)([^[:alnum:]]|$)";

if anyof(
  allof(
    header :regex "Subject" "(^|[^[:alnum:]])(Verification|Authentication|Security)([^[:alnum:]]|$)",
    header :regex "Subject" "(^|[^[:alnum:]])Code([^[:alnum:]]|$)"
  ),
  header :regex "Subject" "(^|[^[:alnum:]])one time pin([^[:alnum:]]|$)",
  header :regex "Subject" "${codePhrase}",
  body :text :regex "${codePhrase}"
) {
  if not string :is "${threadstatus}" "muted" {
    addflag "$notify";
  }

  fileinto "INBOX.05 Notifications.One-Time Codes";
}
