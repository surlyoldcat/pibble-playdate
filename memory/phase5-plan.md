# Phase 5 (Email Notifications) Plan

Epic PD-24. Story PD-43 (requirements). Phase 4 complete as of 2026-12-12 (PD-42 merged, PR #26).

## Status (2026-12-12)
- PD-43 answered (in its comment): new event -> wrangler/lead only; no email for level-change removals, edits (no edit UI yet), or past events; ignore flapping (future 'Are you sure?' prompt); no unsubscribe.
- Sender decided 2026-12-12: mailbox.org SMTP (smtp.mailbox.org 465/587, smtplib) with an app password. SES dropped (mailbox.org DMARC p=reject). Decision recorded in PD-43 comment.
- PD-44 DONE (Rick): app password -> SSM SecureString `/playdate/smtp-password` (us-west-2); `.env` gets SMTP_USER and SMTP_FROM.
- First deploy step: send one test email from a deployed Lambda (mailbox.org may flag logins from AWS IPs).

## Planned design
- DynamoDB Streams (NEW_AND_OLD_IMAGES) on `playdate`; separate notifier Lambda, filtered to EVENT# items.
- INSERT -> new-event email; MODIFY with status change -> current participants; REMOVE -> old participants. Skip events already started.
- One email per recipient; title, PT time, link to #/event/<id>. Limited retries + partial batch failure reporting.
- SMTP_USER/SMTP_FROM + site URL from .env; password read from SSM at cold start (grant ssm:GetParameter + kms:Decrypt). Never send to @example.com test users (allowlist/skip in notifier config).

## Tickets
- [x] PD-44 SMTP credentials setup (Rick)
- [ ] PD-45 Streams notifier + email content. Branch PD-45-email-notifier. Deployed 2026-12-12; synthetic REMOVE test sent 1 email to Rick (SMTP login from AWS OK, PT formatting OK). Events now store `createdBy`; INSERT by a SKIP_EMAIL_DOMAINS (example.com) user sends nothing, so remote test runs don't email real users. infra/app.py exits if SMTP_USER/SMTP_FROM unset (source .env before cdk).
- Rick received the test email. Remote integration + UI tests passed; notifier processed 107 records, sent 0 emails. PR #27 opened.
