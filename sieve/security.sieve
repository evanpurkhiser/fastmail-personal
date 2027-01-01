# Routine sign-in notices
if allof(
  not string :is "${spam}" "Y",
  header :regex "Subject" [
    "^new sign[ -]in (detected on|to|with|and authentication with) .+$",
    "^new (1password|zoom) sign[ -]in (alert|detected)$",
    "^new login( (to|from) .+)?$",
    "^([[]alert[]] |account activity: )new login from .+$",
    "^new poshmark login from .+$",
    "^evan, we noticed a new login$",
    "^(did you sign in from a new device[?]|did you just log in( on a new device)?[?]|sign in from a new device|chase security alert: you signed in with a new device|new device signed in to your kernel account)$",
    "^(confirming your recent login|noun project: please verify your recent login|amazon[.]com: sign-in|your apple account was used to sign in to icloud via a web browser[.])$",
    "^porkbun[.]com [|] account security notice - successful login using webauthn security key$"
  ],
  not header :regex "Subject" "(^|[^[:alnum:]])(attempts?|codes?|blocked|failed|unsuccessful|one[- ]time|magic link|password reset|password chang(e|ed)|email (address )?chang(e|ed)|verification link)([^[:alnum:]]|$)"
) {
  addflag "\\Seen";
  removeflag "$notify";
  fileinto :specialuse "\\Archive" "INBOX.Archive";
  stop;
}
