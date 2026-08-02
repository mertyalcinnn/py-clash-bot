"""Motion validation for stale-model team predictions and weak detections."""

from collections import deque
from dataclasses import dataclass, replace
from math import hypot
from typing import Protocol

import numpy as np

from pyclashbot.detection.katacr_detector import UnitDetection

TRUSTED_CONFIDENCE = 0.70
MAX_TRACK_DISTANCE = 80.0
MIN_VERTICAL_DELTA = 4.0
REQUIRED_DIRECTION_STEPS = 2
MAX_MISSED_FRAMES = 2
FRIENDLY_BELONG = 0
OPPONENT_BELONG = 1


class UnitDetector(Protocol):
    @property
    def available(self) -> bool: ...

    def detect(self, frame: np.ndarray) -> tuple[UnitDetection, ...]: ...


@dataclass
class _MotionTrack:
    label: str
    center: tuple[float, float]
    directions: deque[int]
    missed_frames: int = 0
    resolved_belong: int | None = None

    @property
    def direction_belong(self) -> int | None:
        if len(self.directions) < REQUIRED_DIRECTION_STEPS:
            return None
        recent = tuple(self.directions)[-REQUIRED_DIRECTION_STEPS:]
        if all(direction == 1 for direction in recent):
            return OPPONENT_BELONG
        if all(direction == -1 for direction in recent):
            return FRIENDLY_BELONG
        return None


class MotionAwareUnitDetector:
    """Cross-check unit ownership with consistent vertical movement.

    Clash units owned by the top-side opponent normally advance downward while
    friendly units advance upward. High-confidence detections remain available
    immediately, but their noisy team channel is corrected after two consistent
    steps. Low-confidence detections are withheld until motion establishes team
    ownership, preventing a blanket confidence-threshold regression.
    """

    def __init__(
        self,
        detector: UnitDetector,
        *,
        trusted_confidence: float = TRUSTED_CONFIDENCE,
        max_track_distance: float = MAX_TRACK_DISTANCE,
        min_vertical_delta: float = MIN_VERTICAL_DELTA,
    ) -> None:
        self._detector = detector
        self.trusted_confidence = trusted_confidence
        self.max_track_distance = max_track_distance
        self.min_vertical_delta = min_vertical_delta
        self.reset()

    @property
    def available(self) -> bool:
        return self._detector.available

    def reset(self) -> None:
        self._tracks: list[_MotionTrack] = []

    def detect(self, frame: np.ndarray) -> tuple[UnitDetection, ...]:
        detections = self._detector.detect(frame)
        for track in self._tracks:
            track.missed_frames += 1

        used_tracks: set[int] = set()
        accepted: list[UnitDetection] = []
        for detection in sorted(detections, key=lambda item: item.confidence, reverse=True):
            center = self._center(detection)
            track = self._nearest_track(detection.label, center, used_tracks)
            if track is None:
                track = _MotionTrack(
                    label=detection.label,
                    center=center,
                    directions=deque(maxlen=REQUIRED_DIRECTION_STEPS),
                )
                self._tracks.append(track)
            else:
                delta_y = center[1] - track.center[1]
                direction = 1 if delta_y >= self.min_vertical_delta else -1 if delta_y <= -self.min_vertical_delta else 0
                track.directions.append(direction)
                track.center = center
                track.missed_frames = 0
                direction_belong = track.direction_belong
                if direction_belong is not None:
                    track.resolved_belong = direction_belong
            used_tracks.add(id(track))

            motion_belong = track.resolved_belong
            if detection.confidence < self.trusted_confidence and motion_belong is None:
                continue
            accepted.append(replace(detection, belong=motion_belong if motion_belong is not None else detection.belong))

        self._tracks = [track for track in self._tracks if track.missed_frames <= MAX_MISSED_FRAMES]
        return tuple(accepted)

    def _nearest_track(
        self,
        label: str,
        center: tuple[float, float],
        used_tracks: set[int],
    ) -> _MotionTrack | None:
        candidates = [
            track
            for track in self._tracks
            if track.label == label
            and id(track) not in used_tracks
            and hypot(center[0] - track.center[0], center[1] - track.center[1]) <= self.max_track_distance
        ]
        if not candidates:
            return None
        return min(candidates, key=lambda item: hypot(center[0] - item.center[0], center[1] - item.center[1]))

    @staticmethod
    def _center(detection: UnitDetection) -> tuple[float, float]:
        return ((detection.box[0] + detection.box[2]) / 2, (detection.box[1] + detection.box[3]) / 2)
