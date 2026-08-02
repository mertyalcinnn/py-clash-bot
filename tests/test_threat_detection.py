from collections.abc import Iterable
from pathlib import Path

import numpy as np

from pyclashbot.bot import threat_detection as threat_detection_module
from pyclashbot.bot.threat_detection import LaneThreat, ThreatDetector, ThreatObservation
from pyclashbot.detection.katacr_detector import UnitDetection


def _unit(
    label: str,
    *,
    belong: int = 1,
    confidence: float = 0.9,
    center: tuple[float, float] = (100, 300),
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


class ResettableFakeDetector(FakeDetector):
    def __init__(self, outputs: Iterable[tuple[UnitDetection, ...]]) -> None:
        super().__init__(outputs)
        self.reset_calls = 0

    def reset(self) -> None:
        self.reset_calls += 1


def test_missing_model_pair_returns_unknown_for_both_lanes(tmp_path: Path) -> None:
    detector = ThreatDetector(tmp_path)

    result = detector.detect(np.zeros((633, 419, 3), dtype=np.uint8))

    assert result == ThreatObservation.unknown("model unavailable")


def test_default_detector_repairs_team_with_motion_before_confirming_threat(
    monkeypatch,
    tmp_path: Path,
) -> None:
    raw = FakeDetector(
        [
            (_unit("giant", belong=0, center=(100, 100)),),
            (_unit("giant", belong=0, center=(100, 108)),),
            (_unit("giant", belong=0, center=(100, 116)),),
            (_unit("giant", belong=0, center=(100, 124)),),
        ],
    )
    thresholds: list[float] = []

    def create_detector(model_dir, *, confidence_threshold: float):
        del model_dir
        thresholds.append(confidence_threshold)
        return raw

    monkeypatch.setattr(threat_detection_module, "KataCRDetector", create_detector)
    detector = ThreatDetector(tmp_path)
    frame = np.zeros((633, 419, 3), dtype=np.uint8)

    detector.detect(frame)
    detector.detect(frame)
    pending = detector.detect(frame)
    confirmed = detector.detect(frame)

    assert thresholds == [0.30]
    assert pending.left == LaneThreat.unknown("pending confirmation")
    assert confirmed.left.enemy_card_id == "giant"
    assert confirmed.left.kind == "ground"


def test_reset_clears_wrapped_detector_history() -> None:
    raw = ResettableFakeDetector([])
    detector = ThreatDetector.from_detector(raw)

    detector.reset()

    assert raw.reset_calls == 1


def test_exact_enemy_card_requires_two_of_three_frames() -> None:
    raw = FakeDetector([(_unit("balloon"),), (_unit("balloon"),)])
    detector = ThreatDetector.from_detector(raw)
    frame = np.zeros((633, 419, 3), dtype=np.uint8)

    first = detector.detect(frame)
    second = detector.detect(frame)

    assert first.left == LaneThreat.unknown("pending confirmation")
    assert second.left == LaneThreat(
        kind="air",
        confidence=0.9,
        archetype="air_tank",
        enemy_card_id="balloon",
        unit_label="balloon",
        target_position=(100, 300),
    )
    assert second.right == LaneThreat.unknown("no supported enemy")


def test_confirmation_allows_one_missed_frame_in_history_window() -> None:
    raw = FakeDetector([(_unit("giant"),), (), (_unit("giant"),)])
    detector = ThreatDetector.from_detector(raw)
    frame = np.zeros((633, 419, 3), dtype=np.uint8)

    detector.detect(frame)
    detector.detect(frame)
    result = detector.detect(frame)

    assert result.left.kind == "ground"
    assert result.left.enemy_card_id == "giant"


def test_friendly_and_non_arena_detections_are_excluded_from_enemy_threats() -> None:
    units = (
        _unit("balloon", belong=0),
        _unit("giant", center=(100, 540)),
    )
    detector = ThreatDetector.from_detector(FakeDetector([units, units]))
    frame = np.zeros((633, 419, 3), dtype=np.uint8)

    detector.detect(frame)
    result = detector.detect(frame)

    assert result.left == LaneThreat.unknown("no supported enemy")
    assert result.right == LaneThreat.unknown("no supported enemy")
    assert result.friendly_left_strength == 1
    assert result.friendly_right_strength == 0


def test_friendly_units_past_safe_half_report_push_strength_by_lane() -> None:
    units = (
        _unit("knight", belong=0, center=(100, 260)),
        _unit("musketeer", belong=0, center=(110, 280)),
        _unit("giant", belong=0, center=(320, 430)),
    )
    detector = ThreatDetector.from_detector(FakeDetector([units]))
    frame = np.zeros((633, 419, 3), dtype=np.uint8)

    result = detector.detect(frame)

    assert result.friendly_left_strength == 2
    assert result.friendly_right_strength == 0


def test_ambiguous_unit_reports_combat_type_without_inventing_card_source() -> None:
    units = (_unit("bat", center=(320, 250)),)
    detector = ThreatDetector.from_detector(FakeDetector([units, units]))
    frame = np.zeros((633, 419, 3), dtype=np.uint8)

    detector.detect(frame)
    result = detector.detect(frame)

    assert result.right.kind == "air"
    assert result.right.archetype == "air_swarm"
    assert result.right.enemy_card_id is None
    assert result.right.unit_label == "bat"


def test_air_and_ground_in_same_lane_are_mixed_without_single_card_override() -> None:
    units = (_unit("balloon"), _unit("giant", confidence=0.85))
    detector = ThreatDetector.from_detector(FakeDetector([units, units]))
    frame = np.zeros((633, 419, 3), dtype=np.uint8)

    detector.detect(frame)
    result = detector.detect(frame)

    assert result.left.kind == "mixed"
    assert result.left.enemy_card_id is None


def test_dense_skeleton_group_is_inferred_as_skeleton_army() -> None:
    units = tuple(_unit("skeleton", center=(90 + index * 3, 300 + index * 2)) for index in range(7))
    detector = ThreatDetector.from_detector(FakeDetector([units, units]))
    frame = np.zeros((633, 419, 3), dtype=np.uint8)

    detector.detect(frame)
    result = detector.detect(frame)

    assert result.left.kind == "ground"
    assert result.left.archetype == "ground_swarm"
    assert result.left.enemy_card_id == "skeleton_army"


def test_dense_minion_group_is_inferred_as_minion_horde() -> None:
    units = tuple(_unit("minion", center=(300 + index * 3, 280 + index * 2)) for index in range(5))
    detector = ThreatDetector.from_detector(FakeDetector([units, units]))
    frame = np.zeros((633, 419, 3), dtype=np.uint8)

    detector.detect(frame)
    result = detector.detect(frame)

    assert result.right.kind == "air"
    assert result.right.enemy_card_id == "minion_horde"


def test_unsupported_objects_and_newer_unknowns_fail_closed() -> None:
    units = (_unit("king-tower"), _unit("future-hero"))
    detector = ThreatDetector.from_detector(FakeDetector([units, units]))
    frame = np.zeros((633, 419, 3), dtype=np.uint8)

    detector.detect(frame)
    result = detector.detect(frame)

    assert result == ThreatObservation.unknown("no supported enemy")


def test_reset_requires_fresh_temporal_confirmation() -> None:
    raw = FakeDetector([(_unit("hog-rider"),), (_unit("hog-rider"),), (_unit("hog-rider"),)])
    detector = ThreatDetector.from_detector(raw)
    frame = np.zeros((633, 419, 3), dtype=np.uint8)

    detector.detect(frame)
    assert detector.detect(frame).left.enemy_card_id == "hog"
    detector.reset()

    assert detector.detect(frame).left == LaneThreat.unknown("pending confirmation")


def test_invalid_frame_returns_unknown_without_calling_detector() -> None:
    raw = FakeDetector([])
    detector = ThreatDetector.from_detector(raw)

    result = detector.detect(np.zeros((633, 419), dtype=np.uint8))

    assert result == ThreatObservation.unknown("invalid frame")
