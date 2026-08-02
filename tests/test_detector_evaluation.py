import hashlib
from pathlib import Path
from typing import cast

import cv2
import numpy as np
import pytest

from pyclashbot.bot.threat_detection import LaneThreat, ThreatObservation
from pyclashbot.detection.detector_evaluation import evaluate_detector


class FakeThreatDetector:
    def __init__(self, outputs: list[ThreatObservation]) -> None:
        self.outputs = iter(outputs)
        self.reset_calls = 0

    def reset(self) -> None:
        self.reset_calls += 1

    def detect(self, frame: np.ndarray) -> ThreatObservation:
        assert frame.shape == (633, 419, 3)
        return next(self.outputs)


def _write_frame(path: Path) -> str:
    frame = np.full((633, 419, 3), 127, dtype=np.uint8)
    assert cv2.imwrite(str(path), frame)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _spec(filename: str, digest: str, *, expected_cards: list[str]) -> dict[str, object]:
    return {
        "schema_version": 1,
        "thresholds": {
            "min_card_recall": 0.80,
            "max_negative_false_positive_rate": 0.05,
        },
        "sequences": [
            {
                "id": "validation-sequence",
                "split": "validation",
                "frames": [
                    {
                        "file": filename,
                        "sha256": digest,
                        "expected_cards": expected_cards,
                    },
                ],
            },
        ],
    }


def test_eval_reports_card_recall_and_negative_false_positive_rate(tmp_path: Path) -> None:
    positive = tmp_path / "positive.png"
    negative = tmp_path / "negative.png"
    positive_hash = _write_frame(positive)
    negative_hash = _write_frame(negative)
    spec = {
        "schema_version": 1,
        "thresholds": {
            "min_card_recall": 0.80,
            "max_negative_false_positive_rate": 0.05,
        },
        "sequences": [
            {
                "id": "positive",
                "split": "validation",
                "frames": [
                    {"file": positive.name, "sha256": positive_hash, "expected_cards": ["giant"]},
                ],
            },
            {
                "id": "negative",
                "split": "validation",
                "frames": [
                    {"file": negative.name, "sha256": negative_hash, "expected_cards": []},
                ],
            },
        ],
    }
    detector = FakeThreatDetector(
        [
            ThreatObservation(
                left=LaneThreat(kind="ground", confidence=0.9, enemy_card_id="giant"),
                right=LaneThreat.unknown("none"),
            ),
            ThreatObservation.unknown("none"),
        ],
    )

    report = evaluate_detector(detector, tmp_path, spec, split="validation")

    assert report.card_recall == 1.0
    assert report.negative_false_positive_rate == 0.0
    assert report.passed is True
    assert detector.reset_calls == 2


def test_obviously_wrong_always_unknown_detector_fails_acceptance(tmp_path: Path) -> None:
    frame_path = tmp_path / "frame.png"
    spec = _spec(frame_path.name, _write_frame(frame_path), expected_cards=["giant"])
    detector = FakeThreatDetector([ThreatObservation.unknown("always unknown")])

    report = evaluate_detector(detector, tmp_path, spec, split="validation")

    assert report.card_recall == 0.0
    assert report.passed is False


def test_eval_rejects_frame_whose_checksum_does_not_match(tmp_path: Path) -> None:
    frame_path = tmp_path / "frame.png"
    _write_frame(frame_path)
    detector = FakeThreatDetector([ThreatObservation.unknown("unused")])

    with pytest.raises(ValueError, match="checksum mismatch"):
        evaluate_detector(detector, tmp_path, _spec(frame_path.name, "0" * 64, expected_cards=[]))


@pytest.mark.parametrize(
    ("threshold_name", "invalid_value"),
    [
        ("min_card_recall", -0.01),
        ("min_card_recall", 1.01),
        ("max_negative_false_positive_rate", -0.01),
        ("max_negative_false_positive_rate", 1.01),
        ("min_card_recall", True),
    ],
)
def test_eval_rejects_thresholds_outside_probability_range(
    tmp_path: Path,
    threshold_name: str,
    invalid_value: object,
) -> None:
    frame_path = tmp_path / "frame.png"
    spec = _spec(frame_path.name, _write_frame(frame_path), expected_cards=[])
    thresholds = cast(dict[str, object], spec["thresholds"])
    thresholds[threshold_name] = invalid_value
    detector = FakeThreatDetector([ThreatObservation.unknown("unused")])

    with pytest.raises(ValueError, match="between 0 and 1"):
        evaluate_detector(detector, tmp_path, spec)
