# Phase 3 (MVP Integration) Plan

Written 2026-12-10. Epic PD-22. Backend is deployed (PlayDateStack, us-west-2, account 514422155460); API URL is the `ApiUrl` stack output. Auth is still the placeholder `X-User-Id` header; only user `admin` exists in the table until PD-29 seeds more.

## Decisions (2026-12-10)
- S3 site is public for now (no real data). Plain S3 website endpoint, HTTP only, no CloudFront.
- Keep the "Viewing as" user switcher as a testing aid until Phase 4 auth.
- CORS allows any origin until Phase 4.

## Tickets
- PD-26 Enable CORS on the HTTP API (CDK, redeploy)
- PD-27 Replace mock `web/api.js` with fetch calls (`web/config.js` for base URL, one `setCaller` place for the header) - after PD-26
- PD-28 Adapt `web/app.js` to the real API (switcher via admin `GET /users`, `/users/me`, error display) - after PD-27
- PD-29 Seed test users in the deployed table (avoid ids used by integration tests: lead1-3, wrangler1-3, newbie)
- PD-30 Host the site on S3 (CDK bucket + deployment, URL output) - after PD-27
- PD-31 UI testing against the deployed stack - after all of the above

## Status
- [x] PD-26
- [x] PD-27
- [x] PD-28
- [x] PD-29
- [x] PD-30
- [x] PD-31
