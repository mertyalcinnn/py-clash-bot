# Engineering decisions

## 2026-08-02 — Validate stale labels with local motion before retraining

Status: accepted as an incremental safety layer; insufficient as a replacement

The current 2026 client recordings prove that the installed KataCR detector can
still recognize Giant, but its team/ownership channel flips across adjacent
frames. We will retain the existing local ONNX artifacts behind the
`UnitDetector` boundary and add a motion-aware ownership gate. Weak detections
remain non-actionable until a stable track proves team; the gate never invents
card identity.

We will not adopt the hosted Roboflow candidate because it requires an API key,
uploads frames, and its published recall/annotation quality does not meet this
project's reliable local-counter requirement. Full retraining remains a later
option only after a larger leakage-safe current-client dataset exists.

Acceptance is the versioned, hash-pinned development/validation evaluation in
`docs/detector-v2-eval.json`, followed by Yosssho-only live validation. Battle
policy parameters are outside this decision and remain unchanged.

The first live gate finished 2W/4L with 34.7% of tactical observations still
`unknown/unknown`. Motion validation remains because it reduced friendly-only
false positives from 18.75% to zero on the holdout, but it must not be described
as a complete current-client detector. The next gate requires multiple semantic
archetypes and separate-match holdout data.
