# Phase 6 (Final Polish) Plan

Epic PD-46. Phase 5 complete 2026-12-12 (PD-45 merged, PR #27).
Rick's process: one ticket at a time; open the PR, then wait for his approval/merge before starting the next. Claude updates Jira status + PR link comments.

## Tickets
- [x] PD-47 Confirm prompt on event sign up / remove me. Branch PD-47-confirm-signup. Native confirm() like delete-event. UI tests pass vs local site (start-web.sh -> deployed API). Web change not deployed yet. PR #28 merged.
- [x] PD-48 Location read-only, fixed value "BAS". Branch PD-48-location-readonly. UI only (API still accepts any location); editing an old event sets it to BAS. PR #29 merged.
- [ ] PD-49 New event default time: 3 days ahead at 10:00 AM PT. Branch PD-49-default-event-time. PR open, waiting on Rick. Deploy (web) after PD-49 merges (Rick held deploy until then).

## Notes
- Jira workflow has only To Do / In Progress / Done: keep In Progress while the PR is open, move to Done after merge.
- UI-only changes can be tested with `./start-web.sh` + `PLAYDATE_SITE_URL=http://localhost:8000 uv run pytest tests/ui` (no deploy needed).
