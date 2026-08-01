---
status: in_progress
created_at: "2026-08-01T16:00:00+03:00"
base_commit: "9b64f29f"
wave: 4
depends_on: [01-tactical-policy]
requirements: [VISION-1]
files_modified: [pyclashbot/detection/katacr_detector.py, pyclashbot/bot/threat_detection.py, pyclashbot/bot/card_detection.py, pyclashbot/bot/battle_policy.py, tests/test_katacr_detector.py, tests/test_threat_detection.py, tests/test_battle_policy.py, scripts/install_katacr_models.py, docs/katacr-local-models.md, docs/katacr-model-manifest.json]
must_haves:
  truths:
    - {id: VISION-1, behavior: "A temporally confirmed local opponent-unit detection supplies lane, air/ground type, archetype, and truthful exact-card identity when unambiguous to the existing counter policy."}
  key_links:
    - "BlueStacks BGR frame -> local two-model ONNX decode -> opponent/arena filter -> 2-of-3 lane threat -> BattleObservation -> existing counter selection"
autonomous: false
---

# Plan 04 — Local KataCR perception

## Intent contract

USER outcome: identify opponent unit/card, side/lane, and air/ground type for the existing counter engine. Preserve current battle, emote, and session behavior. Forbidden substitutes: cloud uploads, motion-only identity, automatic model downloads, or claiming post-model cards. Approved solution: user-local KataCR v0.7.13 two-model ONNX inference through existing OpenCV.

## Work and gates

- [x] Decode custom `(1, 89, 10584)` output with class channels separate from `padding_belong`.
- [x] Add aspect-preserving 576×896 letterbox, box remapping, per-model and merged NMS.
- [x] Filter to opponent arena bodies, distinguish unambiguous card ids from ambiguous unit bodies, and require 2-of-3 temporal agreement.
- [x] Prefer the confirmed model lane over noisy visual activity and feed type/archetype/card to `BattleObservation`.
- [x] Add explicit offline SHA-256 installer, provenance/license manifest, and operational documentation; do not commit models.
- [x] Unit/full/lint/type gates and recorded BlueStacks-frame inference.
- [ ] Fresh live battle start/middle/end plus a detected threat-to-defensive-action transition (root verification).

## Evidence

- Focused: `46 passed`.
- Full offline: `132 passed, 15 deselected` (root gate).
- Lint: all nine hooks passed.
- Type check: exit 0 with five pre-existing configured ttkbootstrap warnings.
- Models installed under platform app data with manifest hashes verified.
- Recorded real battle crop: OpenCV inference in 0.793 s, `barbarian` at confidence 0.716847; second observation confirmed left-lane `ground/ground_swarm`.
- Non-battle connection-error frame: a raw spell false positive was excluded and both lanes remained `unknown`.

## Limits

The v0.7.13 weights predate post-May-2024 cards. Runtime semantics remain conservative; ambiguous spawned bodies do not invent a source card. Live action behavior is not verified until a fresh match exercises the exact application path.
