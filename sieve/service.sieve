# Prefer the original SMTP recipient when forwarding rewrites the headers.
set "service" "";
if header :matches "X-Delivered-To" "*@${host}" {
  set "service" "${1}";
} elsif address :matches ["To", "Cc", "Bcc"] "*@${host}" {
  set "service" "${1}";
}
