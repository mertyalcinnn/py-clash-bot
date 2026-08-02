"""Reproducible offline evaluation for current-client threat detection."""

import hashlib
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, cast

import cv2
import numpy as np

from pyclashbot.bot.threat_detection import FRAME_SHAPE, ThreatObservation


class ThreatDetectorLike(Protocol):
    def reset(self) -> None: ...

    def detect(self, frame: np.ndarray) -> ThreatObservation: ...


@dataclass(frozen=True)
class DetectorEvalReport:
    expected_card_total: int
    expected_card_hits: int
    negative_frame_total: int
    negative_false_positive_frames: int
    min_card_recall: float
    max_negative_false_positive_rate: float

    @property
    def card_recall(self) -> float:
        if self.expected_card_total == 0:
            return 0.0
        return self.expected_card_hits / self.expected_card_total

    @property
    def negative_false_positive_rate(self) -> float:
        if self.negative_frame_total == 0:
            return 0.0
        return self.negative_false_positive_frames / self.negative_frame_total

    @property
    def passed(self) -> bool:
        # Both populations are mandatory. This prevents an empty or one-sided
        # fixture set from becoming a self-fulfilling acceptance oracle.
        return (
            self.expected_card_total > 0
            and self.negative_frame_total > 0
            and self.card_recall >= self.min_card_recall
            and self.negative_false_positive_rate <= self.max_negative_false_positive_rate
        )


def _mapping(value: object, description: str) -> Mapping[str, object]:
    if not isinstance(value, dict):
        raise ValueError(f"{description} must be an object")
    return cast(dict[str, object], value)


def _list(value: object, description: str) -> list[object]:
    if not isinstance(value, list):
        raise ValueError(f"{description} must be a list")
    return cast(list[object], value)


def _probability(value: object, description: str) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError(f"{description} must be between 0 and 1")
    number = float(value)
    if not 0.0 <= number <= 1.0:
        raise ValueError(f"{description} must be between 0 and 1")
    return number


def _load_verified_frame(dataset_root: Path, frame_spec: Mapping[str, object]) -> np.ndarray:
    relative_name = frame_spec.get("file")
    expected_hash = frame_spec.get("sha256")
    if not isinstance(relative_name, str) or not isinstance(expected_hash, str):
        raise ValueError("frame file and sha256 must be strings")

    resolved_root = dataset_root.resolve()
    frame_path = (resolved_root / relative_name).resolve()
    if not frame_path.is_relative_to(resolved_root):
        raise ValueError(f"frame path escapes dataset root: {relative_name}")
    if not frame_path.is_file():
        raise ValueError(f"frame missing: {relative_name}")

    actual_hash = hashlib.sha256(frame_path.read_bytes()).hexdigest()
    if actual_hash != expected_hash:
        raise ValueError(f"frame checksum mismatch: {relative_name}")

    frame = cv2.imread(str(frame_path), cv2.IMREAD_COLOR)
    if frame is None or frame.shape != FRAME_SHAPE or frame.dtype != np.uint8:
        shape = None if frame is None else frame.shape
        raise ValueError(f"invalid frame shape or type for {relative_name}: {shape}")
    return frame


def _expected_cards(frame_spec: Mapping[str, object]) -> list[str]:
    values = _list(frame_spec.get("expected_cards"), "expected_cards")
    if not all(isinstance(value, str) for value in values):
        raise ValueError("expected_cards entries must be strings")
    return [value for value in values if isinstance(value, str)]


def _observed_cards(observation: ThreatObservation) -> list[str]:
    return [
        card_id
        for card_id in (observation.left.enemy_card_id, observation.right.enemy_card_id)
        if card_id is not None
    ]


def evaluate_detector(
    detector: ThreatDetectorLike,
    dataset_root: Path,
    spec: Mapping[str, object],
    *,
    split: str = "validation",
) -> DetectorEvalReport:
    """Evaluate one detector against a hash-pinned, split-aware frame spec."""

    if spec.get("schema_version") != 1:
        raise ValueError("unsupported detector evaluation schema")
    thresholds = _mapping(spec.get("thresholds"), "thresholds")
    min_card_recall = _probability(thresholds.get("min_card_recall"), "min_card_recall")
    max_negative_false_positive_rate = _probability(
        thresholds.get("max_negative_false_positive_rate"),
        "max_negative_false_positive_rate",
    )

    expected_card_total = 0
    expected_card_hits = 0
    negative_frame_total = 0
    negative_false_positive_frames = 0

    for raw_sequence in _list(spec.get("sequences"), "sequences"):
        sequence = _mapping(raw_sequence, "sequence")
        if sequence.get("split") != split:
            continue
        detector.reset()
        for raw_frame_spec in _list(sequence.get("frames"), "frames"):
            frame_spec = _mapping(raw_frame_spec, "frame")
            frame = _load_verified_frame(dataset_root, frame_spec)
            expected_cards = _expected_cards(frame_spec)
            observation = detector.detect(frame)
            observed_cards = _observed_cards(observation)

            if expected_cards:
                expected = Counter(expected_cards)
                observed = Counter(observed_cards)
                expected_card_total += sum(expected.values())
                expected_card_hits += sum((expected & observed).values())
            else:
                negative_frame_total += 1
                if observation.left.kind != "unknown" or observation.right.kind != "unknown":
                    negative_false_positive_frames += 1

    return DetectorEvalReport(
        expected_card_total=expected_card_total,
        expected_card_hits=expected_card_hits,
        negative_frame_total=negative_frame_total,
        negative_false_positive_frames=negative_false_positive_frames,
        min_card_recall=min_card_recall,
        max_negative_false_positive_rate=max_negative_false_positive_rate,
    )
