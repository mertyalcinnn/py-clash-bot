"""Compare the legacy and motion-aware threat detectors on pinned frames."""

import argparse
import json
from pathlib import Path
from typing import Literal

from pyclashbot.bot.threat_detection import DEFAULT_MODEL_SUBDIR, ThreatDetector
from pyclashbot.detection.detector_evaluation import (
    DetectorEvalReport,
    ThreatDetectorLike,
    evaluate_detector,
)
from pyclashbot.detection.katacr_detector import KataCRDetector
from pyclashbot.utils.platform import get_app_data_dir

Mode = Literal["baseline", "motion"]
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SPEC = PROJECT_ROOT / "docs" / "detector-v2-eval.json"
DEFAULT_APP_DATA = Path(get_app_data_dir("py-clash-bot"))
DEFAULT_DATASET_ROOT = DEFAULT_APP_DATA / "datasets" / "current-client" / "eval-v1"
DEFAULT_MODEL_DIR = DEFAULT_APP_DATA.joinpath(*DEFAULT_MODEL_SUBDIR)


def create_detector(mode: Mode, model_dir: Path) -> ThreatDetectorLike:
    if mode == "baseline":
        return ThreatDetector.from_detector(KataCRDetector(model_dir, confidence_threshold=0.70))
    return ThreatDetector(model_dir)


def report_payload(report: DetectorEvalReport, *, mode: Mode, split: str) -> dict[str, object]:
    return {
        "mode": mode,
        "split": split,
        "card_recall": report.card_recall,
        "expected_card_hits": report.expected_card_hits,
        "expected_card_total": report.expected_card_total,
        "negative_false_positive_rate": report.negative_false_positive_rate,
        "negative_false_positive_frames": report.negative_false_positive_frames,
        "negative_frame_total": report.negative_frame_total,
        "passed": report.passed,
    }


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("baseline", "motion"), required=True)
    parser.add_argument("--split", choices=("development", "validation"), default="validation")
    parser.add_argument("--spec", type=Path, default=DEFAULT_SPEC)
    parser.add_argument("--dataset-root", type=Path, default=DEFAULT_DATASET_ROOT)
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL_DIR)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    raw_spec = json.loads(args.spec.read_text(encoding="utf-8"))
    if not isinstance(raw_spec, dict):
        raise ValueError("detector evaluation spec must be a JSON object")
    mode: Mode = args.mode
    report = evaluate_detector(
        create_detector(mode, args.model_dir),
        args.dataset_root,
        raw_spec,
        split=args.split,
    )
    print(json.dumps(report_payload(report, mode=mode, split=args.split), indent=2, sort_keys=True))
    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
