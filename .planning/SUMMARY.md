# Balanced battle safety summary

## Implemented

- Tactical Classic 1v1 policy: defense, hold, support, push, and counter-push intents.
- Coarse left/right activity observation and all-available-card fingerprinting.
- Automatic emotes default off; explicit opt-in capped at one successful send per battle.
- Fixed session stop at 60 minutes or 10 actually completed battles, including completed clan war.

## Commits

- `69e467ab` — tactical 1v1 policy.
- `d7263267` — automatic emote control.
- `9d22aea1` — session limits and completed-battle counter.
- `f9eb8ab9` — review fixes for hard timeouts, completion accounting, random-mode emotes, lane arithmetic, and process cleanup.

## Verification

- `make test`: 94 passed, 15 emulator tests deselected (109 collected).
- `make type-check`: exit 0, five configured ttkbootstrap warnings.
- `make lint`: all nine hooks passed.
- `git diff --check`: clean.
- `make build-dmg`: succeeded.
- App: `/Users/mert/development/py-clash-bot/dist/py-clash-bot.app`.
- DMG: `/Users/mert/development/py-clash-bot/dist/py-clash-bot-v0.0.0-local-macos.dmg`.
- Exact built app opened and reached the Idle/Start UI.

## Deviations

- Rule 3 (blocking tool): installed repository-declared `uv` because it was absent.
- Rule 1 (integration formatting): accepted Ruff's one-line import ordering fix in `tests/test_fight_policy.py` found during the Plan 03 full gate.

## Review outcomes

- Independent code and security findings affecting the approved scope were fixed.
- No anti-detection, ban-evasion, or human-impersonation behavior was added.
- Residual policy risk: limits reset when a user manually starts a new session. A cross-session cooldown needs a separate user-approved duration.

## Live acceptance

- **NOT VERIFIED:** a real battle start/middle/end and defense-to-counter transition. BlueStacks remained on its launcher/store instead of opening Clash Royale, so the built app stayed at `Launching BlueStacks 5 (pyclashbot-136)...` and no valid match could be observed.

## Self-Check: PASSED

## Local KataCR perception — 2026-08-01

- Added local two-model KataCR ONNX/OpenCV unit detection with aspect-preserving letterbox, custom team-channel decoding, NMS, opponent/arena filtering, and 2-of-3 temporal confirmation.
- Confirmed model lane/type/archetype and unambiguous card identity now reach the existing counter policy; ambiguous bodies retain unit/type facts without a fabricated source card.
- Models are not bundled or downloaded at battle time. The explicit installer verified both SHA-256 values and placed them in the platform application-data directory; provenance and AGPL model metadata are documented.
- Verification: focused `46 passed`; full offline root gate `132 passed, 15 deselected`; all nine lint hooks passed; type-check exit 0 with five known UI warnings.
- Recorded BlueStacks battle-frame inference detected `barbarian` at confidence `0.716847` and confirmed left-lane `ground/ground_swarm` on the second observation. A non-battle screen's raw spell false positive failed closed to `unknown`.
- **NOT VERIFIED:** fresh live battle action transition using the exact running app; root agent owns that final preview oracle.
