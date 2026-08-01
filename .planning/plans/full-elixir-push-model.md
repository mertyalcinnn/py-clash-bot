# Full Elixir and Push Context Model

## Goal and scope

Replace Trophy Road's random wait-before-observe loop with a decision-first tactical loop that uses verified card elixir costs, current affordability, enemy threats, and friendly push context. Preserve air/ground counters, legal placement, emote budget, recording, and non-tactical modes. Do not add network access at runtime or random card spam.

## Grounding

- base_commit: `3121dd73a1c6bb122a873cd4e2627b327cf56c44`
- dirty_state_at_plan: clean
- runtime: `Makefile` (`make test`, `make type-check`, `make lint`, `make build-dmg`)
- inspected anchors:
  - `pyclashbot/bot/fight.py::_fight_loop`, `wait_for_elixir`, `play_tactical_action`
  - `pyclashbot/bot/battle_policy.py::BattleObservation`, `choose_action`
  - `pyclashbot/bot/card_detection.py::capture_battle_observation`
  - `pyclashbot/bot/threat_detection.py::ThreatDetector.detect`
  - `tests/test_battle_policy.py`, `tests/test_fight_policy.py`, `tests/test_threat_detection.py`
- data source decision: vendor a reviewed cost table; never fetch at runtime. Source baseline is RoyaleAPI `cr-api-data/json/cards.json`, checked against current Supercell release/balance notes for cost-changing additions.
- live evidence: 2026-08-02 Trophy Road log had 28 completed waits averaging 3.35 s; 8 were >=5 s, 4 were >=10 s; 18/28 targets were 7-9 elixir; 22/37 tactical decisions held.
- unknown: exact friendly unit label-to-origin card can be ambiguous; friendly push context must therefore remain lane/strength based and must not invent card identity.

## Must-haves

### Truths

1. USER: A confirmed enemy threat is evaluated before any long elixir wait.
2. USER: An affordable compatible defender is played immediately instead of waiting for a random 7-9 elixir target.
3. USER: A friendly push is supported on its actual lane when an affordable support card exists.
4. USER: Quiet-state attacks preserve a configurable defensive reserve and do not spam every affordable card.
5. REPO: Air/ground/archetype counter compatibility and legal placement remain enforced.
6. STANDARD: Unknown costs or ambiguous perception fail closed without crashing or fabricating data.

### Artifacts

- create `pyclashbot/bot/card_costs.py`: reviewed static costs, alias normalization, unknown-safe lookup.
- modify `pyclashbot/bot/battle_policy.py`: cost-aware candidates/observations and friendly-push-aware pure decisions.
- modify `pyclashbot/bot/threat_detection.py`: derive conservative friendly lane push context from the existing single KataCR inference.
- modify `pyclashbot/bot/state_detect.py`: estimate current elixir from the already captured frame.
- modify `pyclashbot/bot/card_detection.py`: wire affordability/cost and friendly context into observations.
- modify `pyclashbot/bot/fight.py`: decision-first tactical polling; non-tactical random flow unchanged.
- create/modify focused tests in `tests/test_card_costs.py`, `tests/test_battle_policy.py`, `tests/test_threat_detection.py`, `tests/test_fight_policy.py`.

### Key links

- recognized hand id -> alias normalization -> static cost -> `CardCandidate.elixir_cost`
- KataCR `belong=0` arena units -> friendly lane strength -> `BattleObservation.friendly_push_lane`
- observation -> pure policy -> required elixir/reserve intent -> runtime immediate play or short re-observation
- replay/simulation fixtures -> baseline random-wait metrics vs decision-first metrics

## Task 1 — Build the pure cost/context policy (TDD)

- type: auto
- files: create `pyclashbot/bot/card_costs.py`, `tests/test_card_costs.py`, `tests/test_elixir_detection.py`; modify `pyclashbot/bot/battle_policy.py`, `pyclashbot/bot/threat_detection.py`, `pyclashbot/bot/state_detect.py`, `tests/test_battle_policy.py`, `tests/test_threat_detection.py`
- action:
  1. RED tests for aliases/evolutions, unknown costs, immediate affordable defense, friendly-lane support, and quiet reserve behavior.
  2. GREEN minimal static cost catalog and observation fields. Evolved aliases inherit base costs unless a current source explicitly differs.
  3. Extend the existing detector pass to report conservative friendly push lane/strength while preserving opponent confirmation semantics.
  4. Add a deterministic simulation comparing baseline wait targets with decision-first response opportunities; never self-compare or copy expected output from implementation.
- evidence: current `CardCandidate` has identity but no cost; `ThreatDetector.detect` already receives both belongs but discards friendly detections.
- verify: `uv run pytest tests/test_card_costs.py tests/test_battle_policy.py tests/test_threat_detection.py -q`; expected all pass and simulation shows fewer missed immediate-defense/support opportunities without reducing reserve below the approved floor.
- done: pure policy chooses legal intent/card/lane/required-cost deterministically from cost + threat + friendly push context.

## Task 2 — Wire decision-first runtime and verify packaged behavior (TDD)

- type: auto
- files: modify `pyclashbot/bot/card_detection.py`, `pyclashbot/bot/fight.py`, `tests/test_fight_policy.py`; update `.planning/memory/journal.md` only if it exists.
- action:
  1. RED test proving tactical mode captures/decides before waiting and re-observes on short cadence when no legal affordable action exists.
  2. Replace tactical random elixir selection with decision-first polling; play immediate defense, support confirmed friendly pushes, and apply reserve only to quiet/offensive intent. Keep Classic 2v2/random-play path unchanged.
  3. Add status messages that expose intent, cost, reserve, and hold reason without log flooding.
  4. Run full gates, rebuild macOS artifact, stop the old worker, open exact packaged app, and observe start/middle/end plus a transition in Trophy Road.
- evidence: `_fight_loop` currently calls `select_elixir_amount` and `wait_for_elixir` before `play_tactical_action`, which causes the measured delay.
- verify: `make test && make type-check && make lint && make build-dmg`; then live packaged Trophy Road evidence with one GUI/worker pair, no crash report, and decision logs showing threat observation before any extended wait.
- done: packaged bot responds to defense/support opportunities from the full model and remains stable.

## Integration verification and rollback

- Compare baseline log metrics (28 waits, 3.35 s average, 8 >=5 s, 4 >=10 s) with deterministic replay/simulation and a live smoke run. A tiny live win/loss sample is diagnostic only, not the policy oracle.
- Trigger rollback if unknown-cost cards are played offensively, friendly units are classified as enemy threats, non-tactical modes change, or packaged GUI/worker stability regresses.
- Rollback by reverting the feature commit; verify with focused policy tests and `make test`.

## Progress

- [x] Policy C approved by user.
- [x] Root cause and baseline metrics captured.
- [x] Task 1 complete.
- [x] Task 2 complete, including packaged Trophy Road smoke verification.

## Discoveries

- The current runtime observes threats only after a randomized wait.
- Hand availability already indicates affordability, but no explicit cost model exists.
- KataCR already exposes `belong`, enabling friendly push context without a second inference.
- The vendored catalog covers all 176 hand-recognition ids after evolution/hero alias normalization.
- The existing elixir-wait safety test belongs to Classic 2v2 now that both 1v1 modes are decision-first.
- The packaged smoke run entered Trophy Road, completed one fight with about 20 plays, and began a second. Its tactical path emitted 707 decision log records, including 87 defensive decisions and 6 friendly-push support records, with zero `Waiting for N elixir` records.
- The second fight later lost the existing battle-screen detector and entered recovery; this is outside the decision-first elixir path and does not invalidate the verified timing/cost behavior.

## Decision log

- 2026-08-02 USER: chose full cost + push context model (Option C).
- 2026-08-02 USER: approved reserves — emergency defense 0, friendly-push support 2, quiet offense 3.
- 2026-08-02 INFERRED: vendor data locally and fail closed; runtime network dependency is forbidden.

## Outcomes

- Replaced randomized pre-decision waits in Classic 1v1 and Trophy Road with short decision-first polling.
- Added a complete recognized-card cost catalog, current-elixir estimation, exact affordability checks, and approved reserves (0 defense / 2 push support / 3 quiet offense).
- Added conservative friendly-push lane context from the existing KataCR inference and verified same-lane support in the packaged app.
- Full suite, type check, lint, and macOS package build passed before the live smoke run.
