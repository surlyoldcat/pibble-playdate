# Phase 2 (API) Plan

Updated 2026-12-10. Phase 2 complete: PD-12 (OpenAPI), PD-13 (project setup), PD-14 (data model), PD-15, PD-17, PD-18, PD-19. Sources of truth: `api/openapi.yaml`, README "DynamoDB data model", SPEC.md.

Jira epic PD-11 children: PD-15, PD-17, PD-18, PD-19 (PD-16 was removed/merged; ignore). Ticket descriptions were rewritten 2026-12-09 to match the current design. Decided: single Lambda with a router.

## Working rules
- One branch + PR per Jira item. Prompt before pushing/submitting PRs and before any AWS action.
- Placeholder auth: `X-User-Id` header only. Level and isAdmin come from the user record. Keep header handling in one module so Phase 4 (Cognito) swaps it out.
- Approved without asking: boto3, requests, httpx, pytest. Ask first for anything else (moto, aws-cdk-lib, etc.).

## Order of work

### 1. PD-15 Stub Lambda handlers (Done)
- Layout under `src/playdate/`: `handlers/` (events, participants, users), `auth.py` (header -> caller), `models.py` + `rules.py` (pure logic), `responses.py`.
- `rules.py`: `compute_status(participants)` (>=3 participants and >=1 lead), `can_join(level)`.
- Stub handlers for every operation in openapi.yaml, returning canned data in the OpenAPI shapes; 401 on missing header.
- Unit tests for `rules.py` and the auth module.

### 2. PD-18 CDK project (Done) - can run parallel with 1
- `infra/` CDK app (Python): table `playdate` (PK/SK, on-demand, RETAIN, PITR off), GSI1 (GSI1PK/GSI1SK, ALL), Lambda, HTTP/REST API Gateway routes matching openapi.yaml.
- Lambda gets table name via env var and least-privilege table access.
- No deploy without asking. `cdk synth` only until approved.
- aws-cdk-lib + constructs approved 2026-12-09 (add to a separate `infra/` uv project). CDK CLI installed via npm.
- Seed script/custom resource for the initial admin user (decide: script is simpler).

### 3. PD-17 DynamoDB-backed handlers (Done) - after 1, needs table shape from 2
- `repo.py`: get_user, list_users, put_user, get_event, list_upcoming_events (GSI1), put_event, delete_event, per README access patterns 1-11.
- Wire handlers: create/update/delete event (admin), join/leave (`/participants/me`, level check, recompute status), `PUT /users/{id}/level` (rewrite upcoming events, remove user on `none`, recompute status), `GET /users`, `GET /users/me`.
- Update event: if `startsAt` changes, update `GSI1SK`.
- Timestamps stored as fixed-format UTC `YYYY-MM-DDTHH:MM:SSZ`.

### 4. PD-19 API integration tests (Done) - after 3
- Cover: auth 401/403, admin-only event create/delete, join 403 at level none, join/leave idempotence, status transitions (3 leads confirms; 2 wranglers + 1 lead confirms; no lead stays unconfirmed), level change rewriting upcoming events but not past ones.
- Open question: run against DynamoDB Local / moto (needs approval for moto) or the deployed stack. Default proposal: moto locally, optional run against deployed API via env var.

### Notes
- Users endpoints (`GET /users`, `GET /users/me`, `PUT /users/{id}/level`) are folded into PD-15 (stubs) and PD-17 (real). Admin seed is in PD-18.
- Frontend still uses the mocked `web/api.js`; wiring to the real API is Phase 3.

## Status
- [x] PD-15
- [x] PD-18
- [x] PD-17
- [x] PD-19
