"""Optional model-backed air/ground threat perception.

This module deliberately has no image-position fallback: without a usable model,
the truthful answer is ``unknown`` rather than a guessed troop type.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol, Self

import cv2
import numpy as np

ThreatKind = Literal["air", "ground", "mixed", "unknown"]
Lane = Literal["left", "right"]

# Emulator screenshots are OpenCV arrays: height x width x BGR channels.
FRAME_SHAPE = (633, 419, 3)
MODEL_INPUT_SIZE = (224, 224)
MODEL_LABELS: tuple[ThreatKind, ...] = ("air", "ground", "mixed")


class DnnNet(Protocol):
    """Small surface of ``cv2.dnn.Net`` used by the detector."""

    def setInput(self, blob: np.ndarray) -> None:  # noqa: N802 - OpenCV API
        ...

    def forward(self) -> np.ndarray: ...


@dataclass(frozen=True)
class LaneThreat:
    """Threat classification for one arena lane."""

    kind: ThreatKind
    confidence: float
    reason: str | None = None

    @classmethod
    def unknown(cls, reason: str) -> Self:
        return cls(kind="unknown", confidence=0.0, reason=reason)


@dataclass(frozen=True)
class ThreatObservation:
    """Model results for both arena lanes."""

    left: LaneThreat
    right: LaneThreat

    @classmethod
    def unknown(cls, reason: str) -> Self:
        threat = LaneThreat.unknown(reason)
        return cls(left=threat, right=threat)


class ThreatDetector:
    """Classify each lane using an optional three-class OpenCV DNN model.

    The model output contract is one finite probability for each label in
    ``MODEL_LABELS``. Invalid input, loading errors, inference errors and weak
    predictions all degrade to ``unknown``.
    """

    def __init__(self, model_path: str | Path | None, *, confidence_threshold: float = 0.70) -> None:
        self.confidence_threshold = confidence_threshold
        self._net: DnnNet | None = None
        if model_path is None:
            return
        path = Path(model_path)
        if not path.is_file():
            return
        try:
            self._net = cv2.dnn.readNetFromONNX(str(path))
        except (cv2.error, OSError, ValueError):
            self._net = None

    @classmethod
    def from_net(cls, net: DnnNet, *, confidence_threshold: float = 0.70) -> Self:
        """Construct with an injected network, primarily for deterministic tests."""
        detector = cls(None, confidence_threshold=confidence_threshold)
        detector._net = net
        return detector

    def detect(self, frame: np.ndarray) -> ThreatObservation:
        """Return per-lane classifications for an emulator BGR frame."""
        if not isinstance(frame, np.ndarray) or frame.shape != FRAME_SHAPE or frame.dtype != np.uint8:
            return ThreatObservation.unknown("invalid frame")
        if self._net is None:
            return ThreatObservation.unknown("model unavailable")

        midpoint = frame.shape[1] // 2
        try:
            left = self._detect_lane(frame[:, :midpoint])
            right = self._detect_lane(frame[:, midpoint:])
        except (cv2.error, RuntimeError, StopIteration, TypeError, ValueError):
            return ThreatObservation.unknown("inference failed")
        return ThreatObservation(left=left, right=right)

    def _detect_lane(self, lane_frame: np.ndarray) -> LaneThreat:
        assert self._net is not None
        blob = cv2.dnn.blobFromImage(
            lane_frame,
            scalefactor=1.0 / 255.0,
            size=MODEL_INPUT_SIZE,
            mean=(0.0, 0.0, 0.0),
            swapRB=True,
            crop=False,
        )
        self._net.setInput(blob)
        probabilities = np.asarray(self._net.forward(), dtype=np.float64).reshape(-1)
        if probabilities.size != len(MODEL_LABELS) or not np.isfinite(probabilities).all():
            return LaneThreat.unknown("invalid model output")
        if (probabilities < 0.0).any() or (probabilities > 1.0).any():
            return LaneThreat.unknown("invalid model output")

        index = int(np.argmax(probabilities))
        confidence = round(float(probabilities[index]), 6)
        if confidence < self.confidence_threshold:
            return LaneThreat.unknown("low confidence")
        return LaneThreat(kind=MODEL_LABELS[index], confidence=confidence)
