"""Local OpenCV adapter for KataCR's two custom YOLOv8 detectors.

KataCR overloads the final nominal class channel as a binary ``belong``
prediction.  This adapter intentionally decodes that channel separately and
never treats it as an object class.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, Self

import cv2
import numpy as np

MODEL_FILENAMES = ("detector1.onnx", "detector2.onnx")
MODEL_INPUT_WIDTH = 576
MODEL_INPUT_HEIGHT = 896
MODEL_OUTPUT_CHANNELS = 89
MODEL_CLASS_CHANNELS = 84
LETTERBOX_COLOR = (114, 114, 114)

DETECTOR_1_LABELS = (
    "king-tower",
    "queen-tower",
    "cannoneer-tower",
    "dagger-duchess-tower",
    "dagger-duchess-tower-bar",
    "tower-bar",
    "king-tower-bar",
    "bar",
    "bar-level",
    "clock",
    "emote",
    "elixir",
    "ice-spirit-evolution-symbol",
    "evolution-symbol",
    "bat",
    "elixir-golem-small",
    "fire-spirit",
    "skeleton",
    "lava-pup",
    "skeleton-evolution",
    "heal-spirit",
    "ice-spirit",
    "phoenix-egg",
    "bat-evolution",
    "minion",
    "goblin",
    "archer",
    "spear-goblin",
    "bomber",
    "ice-spirit-evolution",
    "electro-spirit",
    "royal-hog",
    "rascal-girl",
    "hog",
    "dirt",
    "mini-pekka",
    "wizard",
    "barbarian",
    "zappy",
    "little-prince",
    "firecracker",
    "valkyrie",
    "bandit",
    "wall-breaker",
    "musketeer",
    "princess",
    "barbarian-evolution",
    "elite-barbarian",
    "guard",
    "knight-evolution",
    "archer-evolution",
    "bomber-evolution",
    "goblin-brawler",
    "bomb",
    "goblin-ball",
    "axe",
    "electro-wizard",
    "mother-witch",
    "elixir-golem-mid",
    "tesla",
    "knight",
    "royal-recruit",
    "ice-wizard",
    "valkyrie-evolution",
    "dart-goblin",
    "mortar",
    "the-log",
    "firecracker-evolution",
    "lumberjack",
    "royal-ghost",
    "miner",
    "night-witch",
    "ram-rider",
    "electro-dragon",
    "hunter",
    "mortar-evolution",
    "executioner",
    "golemite",
    "mega-minion",
    "witch",
    "barbarian-barrel",
    "padding_0",
    "padding_1",
    "padding_2",
    "padding_belong",
)

DETECTOR_2_LABELS = (
    "king-tower",
    "queen-tower",
    "cannoneer-tower",
    "dagger-duchess-tower",
    "dagger-duchess-tower-bar",
    "tower-bar",
    "king-tower-bar",
    "bar",
    "bar-level",
    "clock",
    "emote",
    "elixir",
    "skeleton-king-bar",
    "cannon-cart",
    "tesla-evolution",
    "monk",
    "skeleton-dragon",
    "magic-archer",
    "ice-golem",
    "royal-recruit-evolution",
    "battle-ram",
    "hog-rider",
    "baby-dragon",
    "fisherman",
    "goblin-drill",
    "rascal-boy",
    "cannon",
    "prince",
    "lava-hound",
    "tombstone",
    "wall-breaker-evolution",
    "golden-knight",
    "dark-prince",
    "elixir-collector",
    "archer-queen",
    "battle-healer",
    "goblin-barrel",
    "phoenix-small",
    "fireball",
    "bowler",
    "goblin-cage",
    "pekka",
    "x-bow",
    "inferno-dragon",
    "sparky",
    "rocket",
    "mega-knight",
    "flying-machine",
    "skeleton-barrel",
    "phoenix-big",
    "elixir-golem-big",
    "royal-guardian",
    "barbarian-hut",
    "golem",
    "goblin-giant",
    "mighty-miner",
    "goblin-hut",
    "balloon",
    "giant",
    "furnace",
    "skeleton-king",
    "battle-ram-evolution",
    "inferno-tower",
    "bomb-tower",
    "royal-giant",
    "royal-delivery",
    "giant-snowball",
    "royal-giant-evolution",
    "giant-skeleton",
    "electro-giant",
    "rage",
    "zap",
    "lightning",
    "clone",
    "freeze",
    "poison",
    "earthquake",
    "skeleton-king-skill",
    "graveyard",
    "arrows",
    "tornado",
    "padding_0",
    "padding_1",
    "padding_2",
    "padding_belong",
)

assert len(DETECTOR_1_LABELS) == len(DETECTOR_2_LABELS) == 85


class DnnNet(Protocol):
    """Small ``cv2.dnn.Net`` surface needed by the adapter."""

    def setInput(self, blob: np.ndarray) -> None:  # noqa: N802 - OpenCV API
        ...

    def forward(self) -> np.ndarray: ...


@dataclass(frozen=True)
class LetterboxTransform:
    scale: float
    pad_x: int
    pad_y: int


@dataclass(frozen=True)
class UnitDetection:
    """One local model detection in original screenshot coordinates."""

    label: str
    confidence: float
    belong: int
    box: tuple[float, float, float, float]


def _letterbox(frame: np.ndarray) -> tuple[np.ndarray, LetterboxTransform]:
    """Resize without distortion to KataCR input size and pad symmetrically."""
    height, width = frame.shape[:2]
    scale = min(MODEL_INPUT_WIDTH / width, MODEL_INPUT_HEIGHT / height)
    resized_width = min(MODEL_INPUT_WIDTH, round(width * scale))
    resized_height = min(MODEL_INPUT_HEIGHT, round(height * scale))
    resized = cv2.resize(frame, (resized_width, resized_height), interpolation=cv2.INTER_LINEAR)

    pad_width = MODEL_INPUT_WIDTH - resized_width
    pad_height = MODEL_INPUT_HEIGHT - resized_height
    left = pad_width // 2
    right = pad_width - left
    top = pad_height // 2
    bottom = pad_height - top
    image = cv2.copyMakeBorder(resized, top, bottom, left, right, cv2.BORDER_CONSTANT, value=LETTERBOX_COLOR)
    return image, LetterboxTransform(scale=scale, pad_x=left, pad_y=top)


def _intersection_over_union(first: UnitDetection, second: UnitDetection) -> float:
    ax1, ay1, ax2, ay2 = first.box
    bx1, by1, bx2, by2 = second.box
    width = max(0.0, min(ax2, bx2) - max(ax1, bx1))
    height = max(0.0, min(ay2, by2) - max(ay1, by1))
    intersection = width * height
    first_area = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    second_area = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    union = first_area + second_area - intersection
    return intersection / union if union > 0.0 else 0.0


def _non_maximum_suppression(
    detections: list[UnitDetection],
    *,
    threshold: float,
    class_agnostic: bool,
) -> list[UnitDetection]:
    remaining = sorted(detections, key=lambda item: item.confidence, reverse=True)
    kept: list[UnitDetection] = []
    while remaining:
        chosen = remaining.pop(0)
        kept.append(chosen)
        remaining = [
            candidate
            for candidate in remaining
            if (
                not class_agnostic
                and (candidate.label != chosen.label or candidate.belong != chosen.belong)
            )
            or _intersection_over_union(chosen, candidate) <= threshold
        ]
    return kept


class KataCRDetector:
    """Run the two local KataCR ONNX models using the existing OpenCV runtime."""

    def __init__(
        self,
        model_dir: str | Path | None,
        *,
        confidence_threshold: float = 0.70,
        iou_threshold: float = 0.60,
    ) -> None:
        self.confidence_threshold = confidence_threshold
        self.iou_threshold = iou_threshold
        self._nets: tuple[DnnNet, DnnNet] | None = None
        if model_dir is None:
            return
        paths = tuple(Path(model_dir) / filename for filename in MODEL_FILENAMES)
        if not all(path.is_file() for path in paths):
            return
        try:
            nets = tuple(cv2.dnn.readNetFromONNX(str(path)) for path in paths)
        except (cv2.error, OSError, ValueError):
            return
        self._nets = (nets[0], nets[1])

    @classmethod
    def from_nets(
        cls,
        nets: tuple[DnnNet, DnnNet],
        *,
        confidence_threshold: float = 0.70,
        iou_threshold: float = 0.60,
    ) -> Self:
        detector = cls(None, confidence_threshold=confidence_threshold, iou_threshold=iou_threshold)
        detector._nets = nets
        return detector

    @property
    def available(self) -> bool:
        return self._nets is not None

    def detect(self, frame: np.ndarray) -> tuple[UnitDetection, ...]:
        """Return decoded detections, or an empty tuple on any unsafe input/failure."""
        if (
            not isinstance(frame, np.ndarray)
            or frame.ndim != 3
            or frame.shape[2] != 3
            or frame.dtype != np.uint8
            or frame.size == 0
            or self._nets is None
        ):
            return ()

        try:
            image, transform = _letterbox(frame)
            blob = cv2.dnn.blobFromImage(
                image,
                scalefactor=1.0 / 255.0,
                size=(MODEL_INPUT_WIDTH, MODEL_INPUT_HEIGHT),
                mean=(0.0, 0.0, 0.0),
                swapRB=True,
                crop=False,
            )
            detections: list[UnitDetection] = []
            for net, labels in zip(self._nets, (DETECTOR_1_LABELS, DETECTOR_2_LABELS), strict=True):
                net.setInput(blob)
                output = net.forward()
                decoded = self._decode(output, labels, transform, frame.shape[:2])
                detections.extend(
                    _non_maximum_suppression(decoded, threshold=self.iou_threshold, class_agnostic=False),
                )
        except (cv2.error, MemoryError, RuntimeError, TypeError, ValueError):
            return ()

        merged = _non_maximum_suppression(detections, threshold=self.iou_threshold, class_agnostic=True)
        return tuple(merged)

    def _decode(
        self,
        raw_output: np.ndarray,
        labels: tuple[str, ...],
        transform: LetterboxTransform,
        frame_shape: tuple[int, int],
    ) -> list[UnitDetection]:
        output = np.asarray(raw_output, dtype=np.float32)
        if output.ndim != 3 or output.shape[0] != 1 or output.shape[1] != MODEL_OUTPUT_CHANNELS:
            return []
        if not np.isfinite(output).all():
            return []

        class_scores = output[0, 4 : 4 + MODEL_CLASS_CHANNELS]
        class_indices = np.argmax(class_scores, axis=0)
        confidences = class_scores[class_indices, np.arange(class_scores.shape[1])]
        candidate_indices = np.flatnonzero(confidences >= self.confidence_threshold)
        frame_height, frame_width = frame_shape
        detections: list[UnitDetection] = []
        for candidate_index in candidate_indices:
            label = labels[int(class_indices[candidate_index])]
            if label.startswith("padding_"):
                continue
            center_x, center_y, width, height = output[0, :4, candidate_index]
            x1 = float((center_x - width / 2 - transform.pad_x) / transform.scale)
            y1 = float((center_y - height / 2 - transform.pad_y) / transform.scale)
            x2 = float((center_x + width / 2 - transform.pad_x) / transform.scale)
            y2 = float((center_y + height / 2 - transform.pad_y) / transform.scale)
            box = (
                min(max(x1, 0.0), float(frame_width)),
                min(max(y1, 0.0), float(frame_height)),
                min(max(x2, 0.0), float(frame_width)),
                min(max(y2, 0.0), float(frame_height)),
            )
            if box[2] <= box[0] or box[3] <= box[1]:
                continue
            detections.append(
                UnitDetection(
                    label=label,
                    confidence=round(float(confidences[candidate_index]), 6),
                    belong=int(output[0, -1, candidate_index] > 0.5),
                    box=box,
                ),
            )
        return detections
