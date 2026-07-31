---
status: complete
created_at: "2026-07-31T18:45:00+03:00"
base_commit: "ae9fa18"
dirty_worktree: false
wave: 1
depends_on: []
requirements: [BAT-1, BAT-2]
files_modified: [pyclashbot/bot/battle_policy.py, pyclashbot/bot/card_detection.py, pyclashbot/bot/fight.py, tests/test_battle_policy.py]
must_haves:
  truths:
    - {id: BAT-1, behavior: "Pressure with an available defensive card yields threatened-lane defense."}
    - {id: BAT-2, behavior: "Quiet and threat-cleared states can yield support/push/counter-push instead of permanent defense."}
  artifacts:
    - {path: pyclashbot/bot/battle_policy.py, serves: [BAT-1, BAT-2]}
    - {path: pyclashbot/bot/card_detection.py, serves: [BAT-1]}
    - {path: pyclashbot/bot/fight.py, serves: [BAT-1, BAT-2]}
    - {path: tests/test_battle_policy.py, serves: [BAT-1, BAT-2]}
  key_links:
    - "available hand identities + lane activity -> pure scorer -> legal fight click/hold"
autonomous: true
---

# Plan 01 — Tactical policy

## Purpose / Outcome
Default Classic 1v1 chooses an explainable defensive, support, hold, push, or counter-push action instead of a random hand slot.

## Scope / Non-Goals
Use recognized hand identities, elapsed phase, and coarse friendly-half lane activity. Preserve explicit Random Plays. No unit detector, ML, opponent-elixir inference, or win-rate claim.

## Current State Evidence
Base `ae9fa18`, clean before plan files. Random selector: `fight.py:368-417`; hand identity/activity seams: `card_detection.py:11688-11794`; tests: `Makefile:17`.

## Decisions Required
None. User approved incremental heuristics for Classic 1v1.

## Must Haves
- Truth BAT-1 (USER): pressure plus a defensive card yields a threatened-lane defense.
- Truth BAT-2 (USER): quiet state does not remain permanently defensive; cleared pressure can yield counter-push.
- Artifacts: pure `battle_policy.py`; screenshot adapter in `card_detection.py`; runtime wiring in `fight.py`; deterministic `test_battle_policy.py`.
- Key links: all available slots are fingerprinted -> candidates enter pure scorer -> returned intent controls legal placement/click; no-pressure and mirrored-pressure cases exercise different outputs.

## Intent Contract
Requested: attack and defense balance. Preserve: BlueStacks/ADB, BGR 419x633, recording, stats, Random Plays. Forbidden: stop playing as “defense”, stealth/evasion, reference replay. Approved: local heuristic. Unknown: coarse activity cannot identify ownership/type and must be logged as activity, not enemy fact.

## Acceptance Contract
BAT-1/BAT-2 above. REPO COMP-1: existing BGR fingerprint test stays green. Valid oracle: independently authored structured observations with mirrored/mutated hands. Anti-oracles that always attack, always defend, always choose one lane, or choose unavailable cards must fail.

## Plan of Work
1. **Write tactical policy RED tests** — type `auto`; files `tests/test_battle_policy.py`; assert defense, mirror, hold, counter transition, legal availability, deterministic tie-break. Verify `uv run pytest tests/test_battle_policy.py -q` fails for missing behavior. Done when failures express BAT-1/BAT-2.
2. **Implement and wire policy** — Type: `auto`; depends on Task 1. Files: create `pyclashbot/bot/battle_policy.py`; modify `pyclashbot/bot/card_detection.py` and `pyclashbot/bot/fight.py`. Action: implement immutable observation/candidate/state/action, activity adapter, identify all available cards, explicit hold, reset per-battle state/history, leave `_random_fight_loop` unchanged, and log reason. Acceptance: BAT-1, BAT-2, COMP-1. Verify: `uv run pytest tests/test_battle_policy.py tests/test_card_fingerprint_bgr.py -q`; expected all tests pass. Done: mirrored pressure selects mirrored legal defense, quiet/threat-cleared scenarios select non-random appropriate intents, and BGR regression passes.

## Verification Matrix
Repo root: targeted pytest above (BAT-1/BAT-2/COMP-1), then `make test`; zero failures. Failure means policy or compatibility defect.

## Risks / Rollback
False activity -> conservative hold and logs. Roll back only `fight.py` policy call plus new module/adapter, preserving battle and Random Plays; verify BGR test + `make test`.

## Progress
- [x] RED tests
- [x] Implementation

## Surprises & Discoveries
Default mode is stochastic; its apparent per-battle deque reset is discarded.

## Decision Log
2026-07-31 USER approved incremental heuristic.

## Outcomes & Retrospective
Implemented in commit `69e467ab`. Targeted 13 passed; full offline 58 passed with 15 emulator tests deselected; type-check exit 0; all 9 lint hooks passed. Live behavior remains pending final integration verification.
