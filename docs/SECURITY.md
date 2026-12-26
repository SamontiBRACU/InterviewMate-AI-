# Security and privacy

**In place:** Argon2id passwords; 15-minute access tokens in memory; rotating refresh tokens with reuse detection in
an httpOnly SameSite=Strict cookie; single-use email links; role check on the whole admin router; ownership checks
(others' records return 404); rate limits that fail closed; input validation; audio checked by content and converted
with a restricted FFmpeg; 11 MB request limit; security headers and a content security policy; API docs off in
production; consent before recording and before sending answers to the AI; audio retention; account deletion.

**Known limits:** a copied access token works for up to 15 minutes after logout; no multi-factor login; no database
audit trail (admin changes are logged to the server); no penetration test or independent review; uploaded audio is not
virus-scanned; data is sent to Groq, Google and the email provider, whose free-tier terms apply.
