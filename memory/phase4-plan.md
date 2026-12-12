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
- [-] PD-40 Facebook sign-in: DROPPED 2026-12-11 (Rick decided no Meta login)
- [ ] PD-42 Cognito-only login, branch PD-42-cognito-only-login. Code done 2026-12-12 (POST /users -> cognito.create_user + profile; Add users screen #/add-users; invites/presignup removed; self sign-up off). Deployed 2026-12-12; INVITE# items deleted. Remote integration + UI tests passed 2026-12-12. Remaining: commit + PR.

## Notes
- CDK/pytest in infra need `JSII_RUNTIME_PACKAGE_CACHE=disabled` (~/.cache is group-writable, jsii refuses its package cache).
- Never use `git commit -a`; commit only named paths and check `git show --stat` (user may have unrelated staged edits).
- AWS creds come from the default chain. `.env` holds Cognito/site IDs (old Google OAuth values can be removed) (COGNITO_USER_POOL_ID, COGNITO_CLIENT_ID, COGNITO_DOMAIN, API_URL, SITE_URL). `web/config.js` is gitignored; start-web.sh generates it from `.env`, CDK generates the deployed copy.
