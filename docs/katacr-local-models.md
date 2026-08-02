# Local KataCR unit detection

The tactical Classic 1v1 policy can use two local KataCR ONNX detectors to
identify opponent units, their lane, and their air/ground combat type. Images
remain on the machine: the runtime has no upload or model-download path.

## Install exported models

Obtain or export both KataCR v0.7.13 models, then run this explicit offline
installer from the repository root:

```bash
uv run python scripts/install_katacr_models.py /path/to/detector1.onnx /path/to/detector2.onnx
```

The installer verifies the exact SHA-256 values in
`docs/katacr-model-manifest.json` before atomically copying the files. The
default destination is the platform's `py-clash-bot/models/katacr` application
data directory. Set `PYCLASHBOT_KATACR_MODEL_DIR` to point at another directory.
Both files must be present; a missing, corrupt, or incompatible pair fails
closed to an `unknown` threat and the existing conservative policy remains in
control.

The bot never downloads models when a battle starts. ONNX files are deliberately
not committed or bundled. KataCR's source repository declares MIT for its code,
while these exported models report `AGPL-3.0` in their embedded Ultralytics
metadata. Review that license before obtaining or distributing model files.

## Current-client motion gate

The May 2024 model's unit label is still useful on the 2026 client, but its
`belong` output can flip between friendly and opponent for the same rendered
unit. Runtime inference therefore uses two confidence bands:

- detections at or above 0.70 remain immediately available;
- detections from 0.30 through 0.69 are withheld until a spatial track proves
  ownership from movement direction;
- two consistent downward steps identify a top-side opponent and two upward
  steps identify a friendly unit;
- a proven identity survives stationary attack frames and can change only after
  two consistent steps in the opposite direction.

This gate does not invent a new card label or make a low-confidence prediction
actionable by itself. It only validates ownership for a stable same-label track.
Tracks expire after missed frames and reset between battles.

## Reproduce the current-client evaluation

The hash-pinned labels and acceptance thresholds live in
`docs/detector-v2-eval.json`. The corresponding screenshots stay in application
data because they are captured player data and are not bundled with releases:

```text
~/Library/Application Support/py-clash-bot/datasets/current-client/eval-v1
```

Compare the legacy 0.70 detector and the runtime motion gate from the repository
root:

```bash
uv run python scripts/evaluate_threat_detector.py --mode baseline --split validation
uv run python scripts/evaluate_threat_detector.py --mode motion --split validation
```

The evaluator verifies every image's SHA-256 and exact 419x633 BGR contract,
resets temporal state between sequences, and requires both positive card recall
and friendly-only negative frames. A missing/altered dataset fails closed.

On the 2026-08-02 validation split, both modes found Giant in 14/16 frames
(87.5% recall). The legacy mode falsely reported enemies in 3/16 friendly-only
frames (18.75%); the motion gate reported 0/16 (0%). The declared gate is at
least 80% card recall and at most 5% negative-frame false positives.

This is a narrow Giant/ownership gate, not a claim of complete current-client
card recognition. Its first controlled live run finished 2W/4L and still
produced `unknown/unknown` in 34.7% of tactical observations. Before another
trophy-bearing acceptance run, the local eval set must add separate-match
ground-swarm, air-swarm, building-rusher, tank, and ranged-support labels.

## Runtime truth boundaries

- KataCR detects rendered unit bodies, not the opponent's deck or deployment
  event. An exact card id is emitted only when the unit uniquely identifies its
  source; ambiguous bodies such as a bat or skeleton retain unit/type metadata
  without inventing a card.
- Only detections whose raw or motion-corrected `belong` value marks the
  top-side opponent are considered. Friendly bodies, UI objects, and detections
  outside the arena are ignored.
- A lane threat requires the same interpretation in at least two of the latest
  three frames. Weak, unsupported, or newer post-May-2024 units remain
  `unknown`.
- Air/ground and counter semantics come from `bot/threat_detection.py` and
  `bot/card_matchups.py`, not KataCR's historical ground/flying lists.

The exact model contract, upstream revision, hashes, and export provenance live
in `katacr-model-manifest.json` beside this document.
