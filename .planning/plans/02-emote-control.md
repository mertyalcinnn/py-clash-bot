---
status: complete
created_at: "2026-07-31T18:45:00+03:00"
base_commit: "ae9fa18"
dirty_worktree: true
wave: 2
depends_on: [01-tactical-policy]
requirements: [EMO-1]
files_modified: [pyclashbot/interface/enums.py, pyclashbot/interface/config.py, pyclashbot/interface/ui.py, pyclashbot/__main__.py, pyclashbot/bot/states.py, pyclashbot/bot/fight.py, tests/test_fight_policy.py]
must_haves:
  truths:
    - {id: EMO-1, behavior: "Default sends zero automatic emotes; opt-in sends at most one per battle."}
  artifacts:
    - {path: pyclashbot/interface/enums.py, serves: [EMO-1]}
    - {path: pyclashbot/interface/config.py, serves: [EMO-1]}
    - {path: pyclashbot/interface/ui.py, serves: [EMO-1]}
    - {path: pyclashbot/__main__.py, serves: [EMO-1]}
    - {path: pyclashbot/bot/states.py, serves: [EMO-1]}
    - {path: pyclashbot/bot/fight.py, serves: [EMO-1]}
    - {path: tests/test_fight_policy.py, serves: [EMO-1]}
  key_links:
    - "UIField -> config.JOBS -> ui._JOB_TAB_COLUMNS persistence -> make_job_dictionary -> states -> fight gate"
autonomous: true
---

# Plan 02 — Emote control

## Purpose / Outcome
Automatic battle emotes are off by default; explicit opt-in permits at most one successful emote per battle.

## Scope / Non-Goals
Add one persisted UI toggle and battle-local cap. No timing randomization, detection evasion, or removal of emote capability.

## Current State Evidence
Only call is `fight.py:451-452`; field pipeline is `interface/enums.py` -> `interface/config.py:JOBS` -> `interface/ui.py:_JOB_TAB_COLUMNS` -> `__main__.py:make_job_dictionary` -> `states.py` -> `fight.py`.

## Decisions Required
None. Default off and maximum one per battle approved.

## Must Haves
- Truth EMO-1 (USER): default sends zero; opt-in can send but never exceeds one per battle.
- Artifacts: field/config/UI/job wiring and battle-local gate.
- Key link: UIField -> JOBS -> `_JOB_TAB_COLUMNS` persistence -> job dictionary -> state dispatch -> fight gate.

## Intent Contract
Preserve emote capability and all job settings. Forbidden substitute: delete emotes. Approved: explicit opt-in and deterministic cap.

## Acceptance Contract
Valid oracle uses fake emulator click counts across two battle-local policy instances. Anti-oracles “always send”, “10% per play without cap”, and “never send even opted in” fail.

## Plan of Work
1. **Add RED wiring/gate tests** — Type: `auto`. Files: create `tests/test_fight_policy.py`. Action: assert absent/default false, opted-in eligibility, one-per-battle cap, and reset in a new battle. Acceptance: EMO-1. Verify: `uv run pytest tests/test_fight_policy.py -q`; expected collection/import or assertions fail before production code exists. Done: RED failures distinguish default, opt-in, cap, and reset behavior.
2. **Wire toggle and cap** — Type: `auto`; depends on Task 1. Files: modify `pyclashbot/interface/enums.py`, `pyclashbot/interface/config.py`, `pyclashbot/interface/ui.py`, `pyclashbot/__main__.py`, `pyclashbot/bot/states.py`, and `pyclashbot/bot/fight.py`. Action: add “Allow battle emotes” default false under Options, persist and pass it to the default fight loop, and record battle-local success only after taps. Acceptance: EMO-1. Verify: `uv run pytest tests/test_fight_policy.py -q`; expected all pass. Done: UI-to-fight wiring resolves absent setting false, opted-in emotes remain functional, and a second send in the same battle is suppressed.

## Verification Matrix
Repo root targeted pytest then `make test`; zero default emotes, one opt-in maximum.

## Risks / Rollback
Missing saved key resolves false. If UI migration fails, revert field pipeline together; preserve `send_emote`; run config/UI tests and `make test`.

## Progress
- [x] RED tests
- [x] Wiring

## Surprises & Discoveries
No current toggle, cooldown, or budget exists.

## Decision Log
2026-07-31 USER approved default off / max one.

## Outcomes & Retrospective
Implemented in commit `d7263267`. Targeted 8 passed; Plan 01+02 19 passed; full offline 66 passed with 15 emulator tests deselected; type-check exit 0; all 9 lint hooks passed. Visual UI preview remains pending final integration verification.
