---
status: complete
created_at: "2026-07-31T18:45:00+03:00"
base_commit: "ae9fa18"
dirty_worktree: true
wave: 3
depends_on: [02-emote-control]
requirements: [SAFE-1]
files_modified: [pyclashbot/bot/session_limits.py, pyclashbot/bot/worker.py, pyclashbot/utils/logger.py, pyclashbot/bot/fight.py, pyclashbot/bot/war.py, tests/test_session_limits.py]
must_haves:
  truths:
    - {id: SAFE-1, behavior: "Bot continues below both limits and visibly exits at 60 minutes or 10 completed standard battles, whichever comes first."}
  artifacts:
    - {path: pyclashbot/bot/session_limits.py, serves: [SAFE-1]}
    - {path: pyclashbot/bot/worker.py, serves: [SAFE-1]}
    - {path: pyclashbot/utils/logger.py, serves: [SAFE-1]}
    - {path: pyclashbot/bot/fight.py, serves: [SAFE-1]}
    - {path: pyclashbot/bot/war.py, serves: [SAFE-1]}
    - {path: tests/test_session_limits.py, serves: [SAFE-1]}
  key_links:
    - "successful standard/war battle completion -> Logger completed-battle counter -> worker baseline delta + monotonic time -> pure limit decision -> visible status -> loop return"
autonomous: true
---

# Plan 03 — Session limits

## Purpose / Outcome
Bot visibly stops after 60 minutes or 10 completed battles, whichever occurs first, while manual Stop remains unchanged.

## Scope / Non-Goals
Fixed approved limits in worker safety policy. No jitter, stealth, account-safety guarantee, or CAPTCHA interaction.

## Current State Evidence
Worker loop and five-consecutive-restart stop are `worker.py:98-138`. Add one authoritative `Logger` completed-battle counter. Increment it after successful `do_fight_state()` completion for Classic 1v1, Trophy Road, and Classic 2v2 (`fight.py:98-108`), and only after `war_battle_loop` completed plus post-battle navigation returned to main (`war.py:241-258`); clean “no war available” paths do not increment. Session count is the counter delta from worker-start baseline, so pre-session totals and restarts do not consume the new budget. Manual GUI Stop remains unchanged.

## Decisions Required
None. User approved 60 minutes / 10 battles on 2026-07-31.

## Must Haves
- Truth SAFE-1 (USER): below both boundaries continues; exact time or count boundary stops with a visible reason; earliest wins.
- Artifacts: pure `session_limits.py`, worker integration, `tests/test_session_limits.py`.
- Key link: worker monotonic session start + completed-fight counter snapshot -> pure limit decision -> status message -> loop return; manual shutdown event remains checked.

## Intent Contract
Preserve manual Stop, restart budget, state order, and stats. Forbidden: log-only “stop”, process kill from policy, or stealth delays. Approved fixed 60/10 policy.

## Acceptance Contract
Valid fake-clock/counter tests: below boundary, duration-only, count-only, simultaneous/earliest, exact reason, worker loop exit. Anti-oracle that only logs and continues must fail.

## Plan of Work
1. **Write session-limit RED tests** — Type: `auto`. Files: create `tests/test_session_limits.py`. Action: cover below boundary, duration-only, Classic 1v1/Trophy Road/Classic 2v2/war successful completion, no-war-available exclusion, earliest/simultaneous boundary, pre-session baseline, restart continuity, exact visible reason, actual loop exit, and manual shutdown preservation. Acceptance: SAFE-1. Verify: `uv run pytest tests/test_session_limits.py -q`; expected missing-module/behavior failures. Done: RED suite rejects log-only continuation, missed war counts, false no-war counts, and reset errors.
2. **Implement worker safety** — Type: `auto`; depends on Task 1. Files: create `pyclashbot/bot/session_limits.py`; modify `pyclashbot/bot/worker.py`, `pyclashbot/utils/logger.py`, `pyclashbot/bot/fight.py`, and `pyclashbot/bot/war.py`. Action: add authoritative completed-battle counter at the exact success boundaries above; implement pure 60-minute/10-battle decision; capture monotonic time and counter baseline once at worker-loop start; compare delta after each state iteration, emit exact stop reason, and return while preserving shutdown/restart checks. Acceptance: SAFE-1. Verify: `uv run pytest tests/test_session_limits.py -q`; expected all boundaries, all four included battle flows, no-war path, baseline/restart, reason, and loop-exit tests pass. Done: every actually completed battle consumes one budget unit, below-limit loop continues, and either exact limit ends cleanly.
3. **Full and live verification** — Type: `checkpoint:human-verify`; depends on Task 2. Files: no source modifications. Action: run full gates, build DMG, open exact built app, attach signed-in BlueStacks, and observe Classic 1v1 start/middle/end plus logs. Acceptance: SAFE-1 plus integration evidence for BAT-1/BAT-2/EMO-1. Verify: `make test`, `make type-check`, `make lint`, `make build-dmg`, then `open dist/py-clash-bot.app` if that exact artifact exists (otherwise report the actual artifact path emitted by the build before opening it); expected commands exit 0 and exact built app runs. Done: counts are reported; real app returns to main menu with zero default emotes and policy logs. If defend-to-counter does not naturally occur, mark that live criterion NOT VERIFIED.

## Verification Matrix
Repo root: `uv run pytest tests/test_session_limits.py -q` must cover five boundary classes and loop exit; `make test && make type-check && make lint` all exit 0. Live exact build proves wiring only.

## Risks / Rollback
False stop/counter drift/worker regression trigger rollback. Remove only worker limit call and pure module, preserve manual Stop and all pre-existing worker checks; verify session tests then existing offline suite. A logger-only rollback is forbidden.

## Progress
- [x] RED tests
- [x] Implementation
- [ ] Full/live verification

## Surprises & Discoveries
Existing restart budget resets after any successful state and is not a session cap.

## Decision Log
2026-07-31 USER approved 60 minutes / 10 completed battles.
2026-07-31 STANDARD: count all actually completed battle modes, including clan war; no-battle war visits do not count.
2026-07-31 PLAN-CHECK: maximum review iterations reached; remaining 7-file UI warning accepted under user instruction to proceed after the final requirement blocker was removed.

## Outcomes & Retrospective
Implementation commit: `9d22aea1`. Targeted 15 passed; full offline 81 passed with 15 emulator tests deselected; type-check exit 0 with five configured UI warnings; repository lint passed after one mechanical Plan 02 import-order integration fix. Live verification and final review remain.
