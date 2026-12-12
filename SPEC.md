# PlayDate Project Start Spec

## Objective
The PlayDate project is intended to provide a simple web interface which allows user to sign up for and manage Play Date Events. It has basic roles, scheduling rules, and auth requirements.

This should be a low-cost web app which fronts a serverless API backend on AWS.

## General Requirements
- Simple web interface
- Web UI should be mobile-first or mobile-friendly
- **Anonymous access is not allowed**
- Keeping AWS costs down is a priority
- Scalability and availability are not significant concerns. There will be <10 users, and this is just a helpful tool, not a paid SaaS product.
- Event dates are stored as UTC date/times, but **always** displayed in US Pacific Coast timezone

## User Entities
A user has the following attributes:
- userId
- displayName
- email (for notifications)
- addedAt
- level: `none` | `wrangler` | `lead` (default `none`)
- isAdmin: boolean (default false)

Level and admin are independent. A `lead` is also a wrangler. Admins manage the schedule and assign levels; being an admin does not by itself allow signing up for events.

## PlayDate Event Rules
1. An event is **confirmed** when it has at least 3 participants and at least 1 of them is a `lead`. Leads count toward the 3, so 3 leads confirms an event. Otherwise it is **unconfirmed**.
2. Only users with level `wrangler` or `lead` may sign up for events. Users at level `none` cannot.
3. Only an admin can change a user's level.
4. Users can add and remove themselves from events. Leaving is always allowed, including from a confirmed event (discouraged socially, not enforced).
5. Event status is stored on the event and recomputed on every save (create, join, leave, level change).
6. Only admins can create, edit, or delete events.
7. When an admin changes a user's level, upcoming events containing that user are rewritten: the user's embedded level is updated, and if the new level is `none` the user is removed from those events. Status is recomputed for each. Past events are left unchanged.

## Data Model (DynamoDB)
Single table, participants embedded in the event item.

| PK | SK | Attributes |
|---|---|---|
| `USER#<userId>` | `PROFILE` | displayName, email, addedAt, level, isAdmin |
| `EVENT#<eventId>` | `EVENT` | title, startsAt (UTC), status, participants, gsi1pk=`EVENT`, gsi1sk=startsAt |

- `participants` is a list of `{userId, displayName, level}`. Level is copied in at join time so status can be computed from the event item alone.
- GSI1 (`gsi1pk`, `gsi1sk`) lists events by date.
- No version attribute or optimistic locking; concurrent writes are not a concern at this scale.
- Level changes (rule 7) find upcoming events with a GSI1 query on `startsAt >= now`.

## API Behavior
| Endpoint | Auth | Behavior |
|---|---|---|
| `GET /events`, `GET /events/{id}` | any user | list/detail with status and participants |
| `POST /events`, `PUT /events/{id}`, `DELETE /events/{id}` | admin | rule 6 |
| `PUT /events/{id}/participants/me` | wrangler/lead | join; 403 if level is `none` |
| `DELETE /events/{id}/participants/me` | any participant | leave |
| `GET /users/me` | any user | own profile and level |
| `GET /users` | admin | list users |
| `PUT /users/{id}/level` | admin | set level; applies rule 7 |

Participant changes are only ever made to the caller's own membership (`/participants/me`); no userId is accepted in the request body.

A read-only "reporter" role is out of scope for now.

## Appearance
This should follow the VBAS color scheme (from https://thevbas.org). 
Primary background color: #ffffff
Secondary background color: #aa4c0f
Accent Color: #35779b
Text Color: 002777
Font: a default sans-serif font

## Features
Features will come from the JIRA project:
https://surlymonkey.atlassian.net/jira/software/projects/PD/boards/3?filter=&groupBy=none

Atlassian MCP: site `surlymonkey.atlassian.net`, cloudId `9a36c3f1-1f8c-40f7-8c7b-f4056fae4020`, project key `PD`.

## Frontend
Vanilla HTML/CSS/JS (ES modules, no build step) in `web/`. Hash-based routing. All backend calls go through `web/api.js` (mocked in Phase 1, `fetch` to API Gateway in Phase 3). Run locally with `python3 -m http.server` from `web/`.

## Project Phases
### Phase 1- UI
- mock up basic views for viewing PlayDate events and an event signup form
- create a local site illustrating basic flows
- mock up backend (API) integration with hard-coded responses

### Phase 2- API
- develop REST API spec (OpenAPI)
- stub out Lambda API handlers (Python)
- create integration tests for API
- Add DynamoDB database to store state
- create CDK project for API/db deployment

### Phase 3- MVP integration
- connect local frontend to deployed API Gateway
- build and deploy site to S3
- test UI

### Phase 4- Auth

- Create Cognito user pool

- ~~Set up Cognito socials OIDP link (Google, Facebook)~~ dropped; email + password only

- Create login UI

- Create registration UI

- Apply Cognito auth to API

- Test vanilla Cognito user creation and login

- Test social login

  


### Phase 5- Email Notification
TBD, have to set up SES first.

### Phase 5- Admin
TBD

## Initial Agent Tasks
1. [x] Select frontend framework to use.
2. [x] Build frontend wireframe locally to choose layout, appearence, framework, etc.
3. [x] Update spec and claude files to reflect frontend choice.
4. [x] Prepare JIRA tickets for remaining Phase 1 work.
