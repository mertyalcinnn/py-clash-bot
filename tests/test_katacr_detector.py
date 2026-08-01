from pathlib import Path

import numpy as np

from pyclashbot.detection.katacr_detector import (
    DETECTOR_1_LABELS,
    DETECTOR_2_LABELS,
    KataCRDetector,
    _letterbox,
)


def _empty_output() -> np.ndarray:
    return np.zeros((1, 89, 10_584), dtype=np.float32)


def _prediction(*, class_index: int, confidence: float, belong: float, xywh: tuple[float, ...]) -> np.ndarray:
    output = np.zeros((1, 89, 10_584), dtype=np.float32)
    output[0, :4, 0] = xywh
    output[0, 4 + class_index, 0] = confidence
    output[0, 88, 0] = belong
    return output


class FakeNet:
    def __init__(self, output: np.ndarray) -> None:
        self.output = output
        self.inputs: list[np.ndarray] = []

    def setInput(self, blob: np.ndarray) -> None:  # noqa: N802 - OpenCV API
        self.inputs.append(blob)

    def forward(self) -> np.ndarray:
        return self.output


def test_missing_model_pair_is_unavailable_and_fails_closed(tmp_path: Path) -> None:
    detector = KataCRDetector(tmp_path)

    assert detector.available is False
    assert detector.detect(np.zeros((633, 419, 3), dtype=np.uint8)) == ()


def test_letterbox_preserves_aspect_ratio_and_reports_padding() -> None:
    frame = np.zeros((633, 419, 3), dtype=np.uint8)

    image, transform = _letterbox(frame)

    assert image.shape == (896, 576, 3)
    assert transform.scale == 576 / 419
    assert transform.pad_x == 0
    assert transform.pad_y == 13


def test_detector_uses_rgb_normalized_bchw_input() -> None:
    first = FakeNet(_empty_output())
    second = FakeNet(_empty_output())
    detector = KataCRDetector.from_nets((first, second))
    frame = np.full((633, 419, 3), (10, 20, 30), dtype=np.uint8)

    assert detector.detect(frame) == ()

    assert first.inputs[0].shape == (1, 3, 896, 576)
    assert first.inputs[0].dtype == np.float32
    np.testing.assert_allclose(
        first.inputs[0][0, :, 100, 100],
        np.array([30, 20, 10], dtype=np.float32) / 255,
    )


def test_belong_channel_is_not_considered_a_class_and_box_is_unletterboxed() -> None:
    bat_index = DETECTOR_1_LABELS.index("bat")
    output = _prediction(
        class_index=bat_index,
        confidence=0.91,
        belong=0.99,
        xywh=(288.0, 448.0, 120.0, 180.0),
    )
    detector = KataCRDetector.from_nets((FakeNet(output), FakeNet(_empty_output())))

    detections = detector.detect(np.zeros((633, 419, 3), dtype=np.uint8))

    assert len(detections) == 1
    assert detections[0].label == "bat"
    assert detections[0].belong == 1
    assert detections[0].confidence == 0.91
    np.testing.assert_allclose(
        detections[0].box,
        (165.9, 251.0, 253.1, 381.9),
        atol=0.1,
    )


def test_padding_and_low_confidence_predictions_are_ignored() -> None:
    padding_index = DETECTOR_2_LABELS.index("padding_0")
    output = _prediction(
        class_index=padding_index,
        confidence=0.99,
        belong=1.0,
        xywh=(100.0, 100.0, 20.0, 20.0),
    )
    output[0, 4 + DETECTOR_2_LABELS.index("balloon"), 1] = 0.49
    output[0, 88, 1] = 1.0
    detector = KataCRDetector.from_nets((FakeNet(_empty_output()), FakeNet(output)), confidence_threshold=0.5)

    assert detector.detect(np.zeros((633, 419, 3), dtype=np.uint8)) == ()


def test_duplicate_boxes_from_two_models_are_merged() -> None:
    first_label = DETECTOR_1_LABELS.index("king-tower")
    second_label = DETECTOR_2_LABELS.index("king-tower")
    first = _prediction(class_index=first_label, confidence=0.82, belong=1.0, xywh=(200, 300, 80, 100))
    second = _prediction(class_index=second_label, confidence=0.91, belong=1.0, xywh=(202, 302, 80, 100))
    detector = KataCRDetector.from_nets((FakeNet(first), FakeNet(second)))

    detections = detector.detect(np.zeros((633, 419, 3), dtype=np.uint8))

    assert [(d.label, d.confidence) for d in detections] == [("king-tower", 0.91)]


def test_invalid_frame_never_calls_models() -> None:
    first = FakeNet(_empty_output())
    second = FakeNet(_empty_output())
    detector = KataCRDetector.from_nets((first, second))

    assert detector.detect(np.zeros((633, 419), dtype=np.uint8)) == ()
    assert first.inputs == []
    assert second.inputs == []
