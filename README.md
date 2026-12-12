# pibble-playdate

VBAS Doggo Playgroup Thingy: a small, low-cost web app for signing up for and managing dog play date events. Volunteers sign up for events, leads create and run them, and an admin designates leads. Anonymous access is not allowed.

## Stack
- Frontend: vanilla HTML/CSS/JS (`web/`)
- Backend: AWS serverless (API Gateway, Lambda with Python 3.13, DynamoDB), deployed with CDK
- Auth: AWS Cognito (email + password; social sign-in later)

## Local development
`./start-web.sh` serves the wireframe at http://localhost:8000, and `./stop-web.sh` stops it.

### Tests
`uv run pytest tests` runs unit tests and API integration tests (moto, no AWS access needed).

To run the integration tests against a deployed stack, set `PLAYDATE_API_URL` (plus AWS credentials; `TABLE_NAME` defaults to `playdate`).

UI tests (Playwright, headless Chromium) run against a deployed site: `PLAYDATE_SITE_URL=<WebsiteUrl output> uv run pytest tests/ui`. They are skipped when the variable is unset. One-time browser install: `uv run playwright install chromium`.

Both remote suites create throwaway Cognito users (`pd-itest-*@example.com` / `pd-uitest-*@example.com`, random passwords, no email sent) with matching profiles, get tokens with `ADMIN_USER_PASSWORD_AUTH`, and delete the users, profiles, and events they create afterward (`tests/cognito_users.py`). Pool and client IDs come from the `PlayDateStack` outputs. UI tests sign in by putting tokens in `localStorage`, except one test that goes through the hosted login page.

See `SPEC.md` for requirements and project phases.


## Authentication and authorization

Accounts are created by admins only; self sign-up is disabled in Cognito (PD-42). Login is Cognito email + password.

**Adding users**
1. An admin opens Users → Add users and enters one or more people (email, display name, level).
2. For each person, `POST /users` calls Cognito `AdminCreateUser` and saves a profile keyed by the new `sub`. An email that already exists returns 409; rows are saved one at a time and failures are shown per row.
3. Cognito emails the person a link to the site and a temporary password (valid 7 days). They sign in and must choose a new password.
4. Users at level `none` can view events but not join them until an admin sets `wrangler` or `lead`.

If a Cognito user has no profile (e.g. created by a seed script), one is created on their first API call at level `none` and they are asked for a display name.

**Login and API calls**
- The site uses the OAuth authorization code flow with PKCE against Cognito's hosted login, written in plain JS with no SDK (PD-36). Tokens are stored in the browser. ID and access tokens last 1 hour; the refresh token lasts 90 days, so users rarely log in again.
- Requests send the ID token as `Authorization: Bearer <token>`. `web/auth.js` refreshes it before it expires. An API Gateway JWT authorizer validates it, and the Lambda uses the Cognito `sub` as the `userId` (PD-35).
- Authorization (admin, level checks) stays in the Lambda, based on the user's DynamoDB profile, not Cognito groups.

**Cognito setup** (`infra/stack.py`): Lite tier (free at this scale), email as the username, Cognito's default email for invitations and password resets (no SES; 50 emails/day limit), hosted login domain `pibble-playdate`, and a public web app client with callbacks to the CloudFront URL and `http://localhost:8000/`. Stack outputs: `UserPoolId`, `UserPoolClientId`, `CognitoDomainUrl`.

Social sign-in (Google, Facebook) was dropped (PD-39, PD-40).

## Email notifications

DynamoDB Streams feed a separate notifier Lambda (`src/playdate/notifier.py`), filtered to event items (PD-43, PD-45). It sends through mailbox.org SMTP (`smtp.mailbox.org:465`) as `SMTP_FROM`, logging in as `SMTP_USER` with the app password from the SSM SecureString `/playdate/smtp-password`. `SMTP_USER` and `SMTP_FROM` come from `.env` at deploy time.

| Change | Who is emailed |
|---|---|
| Event created | All `wrangler`/`lead` users |
| Status flips (confirmed ↔ unconfirmed) | The event's current participants |
| Event deleted | The participants it had |

- Nothing is sent for events that have already started, or for level changes and event edits.
- Addresses in `SKIP_EMAIL_DOMAINS` (`example.com`) are never emailed, and events created by such users send no new-event email, so test runs stay silent.
- Each recipient gets their own email. A failed record is retried twice (stream partial batch failures), then dropped; failures are in the notifier's CloudWatch logs.

## DynamoDB data model

Single table `playdate`, on-demand billing, one GSI (`GSI1`, keys `GSI1PK`/`GSI1SK`, projection ALL). Timestamps are UTC ISO 8601 in a fixed format (`2026-12-20T18:00:00Z`) so string order equals time order.

### Items

| Entity | PK | SK | GSI1PK | GSI1SK | Attributes |
|---|---|---|---|---|---|
| User | `USER#<userId>` | `PROFILE` | `USERS` | `<displayName>#<userId>` | `userId`, `displayName`, `email`, `addedAt`, `level`, `isAdmin` |
| Event | `EVENT#<eventId>` | `EVENT` | `EVENTS` | `<startsAt>#<eventId>` | `title`, `location`, `startsAt`, `notes`, `status`, `participants`, `createdBy` |

- `userId`: the Cognito `sub`.
- `eventId`: UUID4 hex, generated by the Lambda.
- `level`: `none` (default), `wrangler`, or `lead`. A lead is also a wrangler. `isAdmin` is independent of level.
- `participants`: list of `{userId, displayName, level}` embedded in the event. Level is copied in at join time, so status is computed from the event item alone.
- `status`: `confirmed` (3 or more participants, at least 1 `lead`) or `unconfirmed`. Stored, and recomputed on every event save (create, join, leave, level change).
- Only `wrangler`/`lead` users can join; only admins create/delete events or set levels. Enforced in the Lambda.
- Users can leave any event at any time. No concurrency control (no version attribute).

### Access patterns

| # | Pattern | Operation |
|---|---|---|
| 1 | List upcoming events, soonest first | Query GSI1: `GSI1PK = EVENTS AND GSI1SK >= <now ISO>` (participants are embedded, so no extra reads) |
| 2 | Get event with participants | `GetItem PK = EVENT#<id>, SK = EVENT` |
| 3 | Events a user is signed up for | Not indexed; filter the pattern 1 result on `participants` (fine at this size) |
| 4 | List users | Query GSI1: `GSI1PK = USERS` |
| 5 | Get one user (auth/level checks) | `GetItem PK = USER#<id>, SK = PROFILE` |
| 6 | Create event (admin) | `PutItem` with `attribute_not_exists(PK)`, empty participants, status `unconfirmed` |
| 7 | Join | `GetItem` user (level check), `GetItem` event, append participant if absent, recompute status, `PutItem` |
| 8 | Leave | `GetItem` event, remove participant, recompute status, `PutItem` |
| 9 | Update event (admin) | `UpdateItem`; if `startsAt` changed, also update `GSI1SK` |
| 10 | Delete event (admin) | `DeleteItem` |
| 11 | Set level (admin) | `UpdateItem` user; then pattern 1 to find upcoming events containing the user, update the embedded level (remove the user if `none`), recompute status, `PutItem` each |
| 12 | Create user (admin) | Cognito `AdminCreateUser`, then `PutItem` user keyed by the returned `sub` |

### Notes
- Pattern 1 excludes past events, which is also why level changes (11) leave past events untouched.
- Users are created by admins (pattern 12). The admin is a normal User item with `isAdmin` set.
- No TTL; old events stay in place.
- CDK: `BillingMode.PAY_PER_REQUEST`, point-in-time recovery off, `RemovalPolicy.DESTROY` (the table is deleted with the stack).
