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

## Types of Users
1. **admin**- there will be a single admin user. this will be a site admin/superuser. this user cannot sign up for Play Date events. this user will be defined at the system level (no registration.) This user will be called "admin" in documentation and specs.
2. **volunteer**- these are the regular app users. they can register, sign up for events, view data, etc.  When I refer to "users" in features or documentation, it means these volunteer users.

Volunteer users will have an Active/Inactive flag.

## Volunteer Roles
All volunteer users are in the "participant" role. This role means the user can sign up for Play Date events.

"Leads" are a subset of users responsible for coordinating and leading Play Date sessions. Leads can create events and edit participants for an event. Leads can also Delete an event.

The admin user is responsible for designating users as "leads".

## PlayDate Event Rules
1. Any event requires at least 3 volunteers to sign up
2. All events require at least 1 lead. In many cases, the Lead will actually create the event and sign themselves up. But the rule is "at least 1 Lead."
3. (Advanced) Users can remove themselves from events if the event is more than 24h in the future. If there is less than 24h, they will need to contact the Lead for that event to be removed.
4. Event notifications will have their own rules, TBD.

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
- TBD: Cognito or other?


### Phase 5- Email Notification
TBD

### Phase 5- Admin
TBD

## Initial Agent Tasks
1. [x] Select frontend framework to use.
2. [x] Build frontend wireframe locally to choose layout, appearence, framework, etc.
3. [x] Update spec and claude files to reflect frontend choice.
4. [x] Prepare JIRA tickets for remaining Phase 1 work.
