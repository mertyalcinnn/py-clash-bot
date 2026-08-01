from pathlib import Path

import numpy as np

from pyclashbot.bot.threat_detection import LaneThreat, ThreatDetector, ThreatObservation


class FakeNet:
    def __init__(self, outputs: list[np.ndarray]) -> None:
        self.outputs = iter(outputs)
        self.inputs: list[np.ndarray] = []

    def setInput(self, blob: np.ndarray) -> None:  # noqa: N802 - OpenCV API
        self.inputs.append(blob)

    def forward(self) -> np.ndarray:
        return next(self.outputs)


def test_missing_model_returns_unknown_for_both_lanes(tmp_path: Path) -> None:
    detector = ThreatDetector(tmp_path / "missing.onnx")

    result = detector.detect(np.zeros((633, 419, 3), dtype=np.uint8))

    assert result == ThreatObservation.unknown("model unavailable")


def test_model_classifies_each_lane_independently() -> None:
    net = FakeNet(
        [
            np.array([[0.91, 0.06, 0.03]], dtype=np.float32),
            np.array([[0.02, 0.08, 0.90]], dtype=np.float32),
        ]
    )
    detector = ThreatDetector.from_net(net, confidence_threshold=0.70)

    result = detector.detect(np.zeros((633, 419, 3), dtype=np.uint8))

    assert result.left == LaneThreat("air", 0.91, None)
    assert result.right == LaneThreat("mixed", 0.90, None)
    assert len(net.inputs) == 2


def test_low_confidence_and_nan_outputs_are_unknown() -> None:
    net = FakeNet(
        [
            np.array([[0.40, 0.35, 0.25]], dtype=np.float32),
            np.array([[np.nan, 0.90, 0.10]], dtype=np.float32),
        ]
    )
    detector = ThreatDetector.from_net(net, confidence_threshold=0.70)

    result = detector.detect(np.zeros((633, 419, 3), dtype=np.uint8))

    assert result.left.kind == "unknown"
    assert result.left.reason == "low confidence"
    assert result.right.kind == "unknown"
    assert result.right.reason == "invalid model output"


def test_wrong_frame_shape_never_calls_model_and_returns_unknown() -> None:
    net = FakeNet([])
    detector = ThreatDetector.from_net(net)

    result = detector.detect(np.zeros((633, 419), dtype=np.uint8))

    assert result == ThreatObservation.unknown("invalid frame")
    assert net.inputs == []


def test_forward_failure_returns_unknown_without_crashing() -> None:
    class BrokenNet:
        def setInput(self, blob: np.ndarray) -> None:  # noqa: N802 - OpenCV API
            del blob

        def forward(self) -> np.ndarray:
            raise RuntimeError("bad model")

    result = ThreatDetector.from_net(BrokenNet()).detect(np.zeros((633, 419, 3), dtype=np.uint8))

    assert result == ThreatObservation.unknown("inference failed")
