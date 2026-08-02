from collections.abc import Iterable

import numpy as np

from pyclashbot.detection.katacr_detector import UnitDetection
from pyclashbot.detection.motion_unit_detector import MotionAwareUnitDetector


def _unit(
    *,
    confidence: float = 0.9,
    belong: int = 0,
    center: tuple[float, float] = (100.0, 100.0),
    label: str = "giant",
) -> UnitDetection:
    x, y = center
    return UnitDetection(label, confidence, belong, (x - 10, y - 10, x + 10, y + 10))


class FakeDetector:
    available = True

    def __init__(self, outputs: Iterable[tuple[UnitDetection, ...]]) -> None:
        self.outputs = iter(outputs)

    def detect(self, frame: np.ndarray) -> tuple[UnitDetection, ...]:
        del frame
        return next(self.outputs)


FRAME = np.zeros((633, 419, 3), dtype=np.uint8)


def test_consistent_downward_motion_repairs_wrong_friendly_team() -> None:
    raw = FakeDetector(
        [
            (_unit(center=(100, 100)),),
            (_unit(center=(101, 108)),),
            (_unit(center=(102, 116)),),
        ],
    )
    detector = MotionAwareUnitDetector(raw)

    assert detector.detect(FRAME)[0].belong == 0
    assert detector.detect(FRAME)[0].belong == 0
    assert detector.detect(FRAME)[0].belong == 1


def test_proven_team_is_retained_while_unit_stops_to_attack() -> None:
    raw = FakeDetector(
        [
            (_unit(center=(100, 100)),),
            (_unit(center=(100, 108)),),
            (_unit(center=(100, 116)),),
            (_unit(center=(100, 116)),),
            (_unit(center=(100, 116)),),
        ],
    )
    detector = MotionAwareUnitDetector(raw)

    for _ in range(4):
        detector.detect(FRAME)

    assert detector.detect(FRAME)[0].belong == 1


def test_consistent_upward_motion_repairs_wrong_opponent_team() -> None:
    raw = FakeDetector(
        [
            (_unit(belong=1, center=(100, 120)),),
            (_unit(belong=1, center=(101, 112)),),
            (_unit(belong=1, center=(102, 104)),),
        ],
    )
    detector = MotionAwareUnitDetector(raw)

    assert detector.detect(FRAME)[0].belong == 1
    assert detector.detect(FRAME)[0].belong == 1
    assert detector.detect(FRAME)[0].belong == 0


def test_low_confidence_detection_is_withheld_until_motion_proves_team() -> None:
    raw = FakeDetector(
        [
            (_unit(confidence=0.4, center=(100, 100)),),
            (_unit(confidence=0.4, center=(100, 108)),),
            (_unit(confidence=0.4, center=(100, 116)),),
        ],
    )
    detector = MotionAwareUnitDetector(raw)

    assert detector.detect(FRAME) == ()
    assert detector.detect(FRAME) == ()
    assert detector.detect(FRAME)[0].belong == 1


def test_inconsistent_motion_does_not_promote_low_confidence_detection() -> None:
    raw = FakeDetector(
        [
            (_unit(confidence=0.4, center=(100, 100)),),
            (_unit(confidence=0.4, center=(100, 108)),),
            (_unit(confidence=0.4, center=(100, 103)),),
        ],
    )
    detector = MotionAwareUnitDetector(raw)

    assert detector.detect(FRAME) == ()
    assert detector.detect(FRAME) == ()
    assert detector.detect(FRAME) == ()


def test_distant_same_label_does_not_inherit_an_unrelated_track() -> None:
    raw = FakeDetector(
        [
            (_unit(confidence=0.4, center=(40, 100)),),
            (_unit(confidence=0.4, center=(300, 108)),),
            (_unit(confidence=0.4, center=(300, 116)),),
        ],
    )
    detector = MotionAwareUnitDetector(raw)

    assert detector.detect(FRAME) == ()
    assert detector.detect(FRAME) == ()
    assert detector.detect(FRAME) == ()


def test_reset_discards_motion_history() -> None:
    raw = FakeDetector(
        [
            (_unit(confidence=0.4, center=(100, 100)),),
            (_unit(confidence=0.4, center=(100, 108)),),
            (_unit(confidence=0.4, center=(100, 116)),),
        ],
    )
    detector = MotionAwareUnitDetector(raw)

    assert detector.detect(FRAME) == ()
    assert detector.detect(FRAME) == ()
    detector.reset()

    assert detector.detect(FRAME) == ()
