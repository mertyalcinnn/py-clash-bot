from pathlib import Path

from pyclashbot.detection.detector_evaluation import DetectorEvalReport
from scripts import evaluate_threat_detector


def test_baseline_mode_uses_legacy_confidence_threshold(monkeypatch, tmp_path: Path) -> None:
    thresholds: list[float] = []
    sentinel = object()

    class FakeRawDetector:
        def __init__(self, model_dir: Path, *, confidence_threshold: float) -> None:
            assert model_dir == tmp_path
            thresholds.append(confidence_threshold)

    monkeypatch.setattr(evaluate_threat_detector, "KataCRDetector", FakeRawDetector)
    monkeypatch.setattr(
        evaluate_threat_detector.ThreatDetector,
        "from_detector",
        classmethod(lambda cls, detector: sentinel),
    )

    detector = evaluate_threat_detector.create_detector("baseline", tmp_path)

    assert detector is sentinel
    assert thresholds == [0.70]


def test_report_payload_includes_gate_metrics() -> None:
    report = DetectorEvalReport(
        expected_card_total=16,
        expected_card_hits=14,
        negative_frame_total=16,
        negative_false_positive_frames=0,
        min_card_recall=0.80,
        max_negative_false_positive_rate=0.05,
    )

    assert evaluate_threat_detector.report_payload(report, mode="motion", split="validation") == {
        "mode": "motion",
        "split": "validation",
        "card_recall": 0.875,
        "expected_card_hits": 14,
        "expected_card_total": 16,
        "negative_false_positive_rate": 0.0,
        "negative_false_positive_frames": 0,
        "negative_frame_total": 16,
        "passed": True,
    }
