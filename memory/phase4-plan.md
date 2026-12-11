# Phase 4 (Auth) Plan

Epic PD-23. AUTH.md design notes were deleted 2026-12-10 at user request (recommendations captured in PD-33..PD-38 descriptions). Social login (Google/Facebook) deferred on 2026-12-10; email + password only for now.

## Tickets
- [x] PD-32 Serve site over HTTPS via CloudFront (merged, PR #18; site URL in `.env` as SITE_URL)
- [x] PD-33 Cognito user pool + hosted login (deployed 2026-12-10; IDs in `.env`; merged)
- [x] PD-34 Invite allowlist: INVITE# items, admin /invites API, pre sign-up trigger - after PD-33 (deployed 2026-12-10; merged)
- [x] PD-35 JWT authorizer on HTTP API, userId = sub, lazy profile creation, PUT /users/me - after PD-33 (deployed 2026-12-10; merged). Client allows ADMIN_USER_PASSWORD_AUTH for test tokens.
- [x] PD-36 Web login/logout (PKCE, no Amplify), remove "Viewing as" switcher - after PD-33, PD-35 (deployed 2026-12-10; merged). New profiles start with empty displayName; UI prompts for it.
- [x] PD-37 Admin UI: invites + pending users - after PD-34, PD-36 (deployed 2026-12-10; PR #24; invited + uninvited flows verified by user). Test invite addresses are listed in the PD-37 ticket description.
- [x] PD-38 Seeding + integration/UI tests on Cognito identities - after PD-35, PD-36 (deployed 2026-12-10; merged). Old non-sub profiles + 2 events deleted; user seeded as admin (lead) via seed_admin.py.
- [ ] PD-39 Google sign-in (needs Rick's Google OAuth client; values in SOCIAL_LOGIN.md)
- [-] PD-40 Facebook sign-in: DROPPED 2026-12-11 (Rick decided no Meta login)

## Notes
- CDK/pytest in infra need `JSII_RUNTIME_PACKAGE_CACHE=disabled` (~/.cache is group-writable, jsii refuses its package cache).
- Social login values worksheet: `SOCIAL_LOGIN.md` (user fills in as Google/Meta apps are created).
- Never use `git commit -a`; commit only named paths and check `git show --stat` (user may have unrelated staged edits).
- AWS creds come from the default chain. `.env` holds Google OAuth values and Cognito/site IDs (COGNITO_USER_POOL_ID, COGNITO_CLIENT_ID, COGNITO_DOMAIN, API_URL, SITE_URL). `web/config.js` is gitignored; start-web.sh generates it from `.env`, CDK generates the deployed copy.
- Privacy/TOS pages: `web/privacy.html`, `web/terms.html` (needed for Google consent screen).
