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

## Runtime truth boundaries

- KataCR detects rendered unit bodies, not the opponent's deck or deployment
  event. An exact card id is emitted only when the unit uniquely identifies its
  source; ambiguous bodies such as a bat or skeleton retain unit/type metadata
  without inventing a card.
- Only detections whose KataCR `belong` channel marks the top-side opponent are
  considered. Friendly bodies, UI objects, and detections outside the arena are
  ignored.
- A lane threat requires the same interpretation in at least two of the latest
  three frames. Weak, unsupported, or newer post-May-2024 units remain
  `unknown`.
- Air/ground and counter semantics come from `bot/threat_detection.py` and
  `bot/card_matchups.py`, not KataCR's historical ground/flying lists.

The exact model contract, upstream revision, hashes, and export provenance live
in `katacr-model-manifest.json` beside this document.
