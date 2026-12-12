# Phase 6 (Final Polish) Plan

Epic PD-46. Phase 5 complete 2026-12-12 (PD-45 merged, PR #27).
Rick's process: one ticket at a time; open the PR, then wait for his approval/merge before starting the next. Claude updates Jira status + PR link comments.

## Tickets
- [ ] PD-47 Confirm prompt on event sign up / remove me. Branch PD-47-confirm-signup. Native confirm() like delete-event. UI tests pass vs local site (start-web.sh -> deployed API). Web change not deployed yet.
- [ ] PD-48 Location read-only, fixed value "BAS"
- [ ] PD-49 New event default time: 3 days ahead at 10:00 AM PT

## Notes
- UI-only changes can be tested with `./start-web.sh` + `PLAYDATE_SITE_URL=http://localhost:8000 uv run pytest tests/ui` (no deploy needed).
