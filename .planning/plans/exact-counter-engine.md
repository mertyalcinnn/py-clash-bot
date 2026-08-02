# Exact Counter Engine

## Goal and scope

Add a deterministic hybrid counter engine for Trophy Road and Classic 1v1: prefer reviewed exact counters for a detected enemy card, rank only affordable/legal cards in the current hand, and fall back to the existing air/ground/archetype capability policy. Preserve reserves, target-aware spells, adaptive tower pressure, emote safety, and non-tactical 2v2 behavior. No runtime network dependency and no claim of a universal perfect counter under every level/placement interaction.

## Grounding

- base_commit: `d59fb7a803803ad9c3581c62734512a772a059e8`
- dirty_state_at_plan: clean
- inspected anchors:
  - `pyclashbot/bot/card_matchups.py::_ENEMY_PROFILES`, `get_enemy_card_profile`
  - `pyclashbot/bot/card_capabilities.py::_CAPABILITIES`
  - `pyclashbot/bot/battle_policy.py::_choose_defensive_candidate`, `_counter_score`
  - `pyclashbot/bot/threat_detection.py::UNIT_THREAT_PROFILES`
  - `tests/test_card_matchups.py`, `tests/test_battle_policy.py`
- current behavior: exact enemy identity is reduced to an archetype; all splash answers tie for swarms, then placement role/slot decides.
- source policy: reviewed static data only; current Supercell balance notes are research input, never fetched at runtime.

## Must-haves

### Truths

1. USER: Skeleton Army prefers an available verified splash answer such as Wizard over an unrelated defender.
2. USER: exact Balloon, tank, building-rusher, Inferno, swarm, and ranged-support identities select explicit affordable counters when present.
3. REPO: if no exact counter is available, existing kind/archetype compatibility remains the safe fallback.
4. STANDARD: aliases/evolutions/heroes normalize to the base interaction table.
5. STANDARD: exact ranking never bypasses affordability, air/ground legality, or confirmed spell target requirements.

### Artifacts

- modify `pyclashbot/bot/card_matchups.py`: reviewed exact counter priority table and normalized lookup API.
- modify `pyclashbot/bot/battle_policy.py`: exact-match score ahead of archetype score, with explainable reason.
- modify `pyclashbot/bot/card_capabilities.py`: fill only verified defensive capabilities required by the exact table.
- modify tests in `tests/test_card_matchups.py` and `tests/test_battle_policy.py`.

### Key links

- KataCR unit identity -> normalized enemy card id -> exact counter priority -> current hand candidates.
- exact counter candidate -> affordability/target legality filters -> deterministic selection.
- missing exact candidate -> existing `_counter_score` fallback.

## Task 1 — Exact lookup and selection (TDD)

- type: auto
- files: modify `pyclashbot/bot/card_matchups.py`, `pyclashbot/bot/battle_policy.py`, `tests/test_card_matchups.py`, `tests/test_battle_policy.py`
- action: RED tests for Skeleton Army, Balloon, ground tank, Inferno, alias normalization, affordability, and fallback; GREEN static priority lookup and exact-first score; REFACTOR names/reasons.
- verify: `uv run pytest tests/test_card_matchups.py tests/test_battle_policy.py -q`
- done: exact known interactions win deterministically without bypassing safety filters.

## Task 2 — Coverage, package, and live proof (TDD)

- type: auto
- files: modify `pyclashbot/bot/threat_detection.py`, `tests/test_threat_detection.py`; update this plan outcomes.
- action: infer multi-body card identities and cluster centroids; run full gates; build macOS package; start exact package and observe Trophy Road decisions/reasons.
- verify: `uv run pytest && make type-check && make lint && make build-dmg`; live log contains explicit exact-counter reason or a truthful fallback reason and no crash.
- done: packaged bot uses the hybrid engine and remains stable.

## Risks and rollback

- Card levels, evolutions, positioning, and combined pushes can change a nominal interaction; priorities are preferences, not unconditional plays.
- Unknown identities remain fail-safe; never fabricate a match.
- Revert the feature commit if exact scoring selects an incompatible/illegal card or suppresses a better emergency defense.

## Progress

- [x] User authorized autonomous execution without further questions.
- [x] Hybrid exact-first design selected as recommended default.
- [x] Task 1 complete.
- [x] Task 2 implementation and full offline gates complete.
- [x] macOS app and DMG rebuilt from the exact-counter source.
- [x] Live packaged Trophy Road flow recovered from connection conflicts, reached battle, and emitted truthful tactical decisions without a crash.

## Discoveries

- KataCR reports spawned bodies, so individual skeleton/minion labels do not inherently identify Skeleton Army or Minion Horde.
- Conservative count inference is required before exact-counter lookup: 6+ skeleton bodies, 5+ minions, 4+ barbarians/bats, or 3+ royal hogs in one lane.
- Spell targeting improves when the confirmed cluster centroid is used rather than the single highest-confidence unit center.

## Decision log

- 2026-08-02 USER: requested enemy-card-specific counters and gave Skeleton Army -> Wizard as example.
- 2026-08-02 USER: requested no further questions and autonomous completion.
- 2026-08-02 INFERRED: exact tables are priority preferences constrained by affordability and legality, not unconditional hard-coded plays.

## Outcomes

- Added an exact-first interaction table for common swarms, air threats, tanks,
  building rushers, Inferno units, and ranged support.
- Exact priorities run only after affordability, target compatibility, and
  air/ground legality filters; unknown/unavailable counters keep the existing
  archetype fallback.
- Dense spawned bodies now infer Skeleton Army, Minion Horde, Barbarians,
  Royal Hogs, or Bats; spell targets use the cluster centroid.
- Verification: focused exact-policy suite passed 63 tests; final offline suite
  passed 170 tests with 15 emulator tests deselected; all 9 lint hooks passed;
  type-check exited 0 with 5 known Tkinter stub warnings; macOS app and DMG built.
- Packaged live run confirmed connection-interruption recovery, main-menu
  detection, Trophy Road start, battle detection, and live tactical decisions;
  a detected ground swarm was defended with Wizard. The exact identity-specific
  reason remains deterministically covered by unit tests because that battle's
  visible body cluster did not meet the conservative card-identity threshold.
  The full fight completed after approximately 22 card plays and the bot
  returned to the main menu without a crash.
