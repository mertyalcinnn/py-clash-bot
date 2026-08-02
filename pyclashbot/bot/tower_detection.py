"""Conservative enemy princess-tower state tracking from battle frames."""

from dataclasses import dataclass, field
from typing import Literal

import numpy as np

Lane = Literal["left", "right"]

_TOWER_ROIS: dict[Lane, tuple[slice, slice]] = {
    "left": (slice(145, 215), slice(80, 150)),
    "right": (slice(145, 215), slice(270, 340)),
}


@dataclass
class EnemyTowerTracker:
    """Confirm a persistent tower-region change before reporting a destroyed lane."""

    required_hits: int = 3
    mean_difference_threshold: float = 35.0
    _baseline: np.ndarray | None = field(default=None, init=False, repr=False)
    _hits: dict[Lane, int] = field(default_factory=lambda: {"left": 0, "right": 0}, init=False)
    _destroyed: set[Lane] = field(default_factory=set, init=False)

    def reset(self, baseline: np.ndarray) -> None:
        self._baseline = baseline.copy()
        self._hits = {"left": 0, "right": 0}
        self._destroyed.clear()

    def observe(self, frame: np.ndarray) -> Lane | None:
        if self._baseline is None or frame.shape != self._baseline.shape:
            return None
        for lane, roi in _TOWER_ROIS.items():
            if lane in self._destroyed:
                continue
            current = frame[roi].astype(np.float32)
            baseline = self._baseline[roi].astype(np.float32)
            changed = float(np.mean(np.abs(current - baseline))) >= self.mean_difference_threshold
            self._hits[lane] = self._hits[lane] + 1 if changed else 0
            if self._hits[lane] >= self.required_hits:
                self._destroyed.add(lane)
        if len(self._destroyed) == 1:
            return next(iter(self._destroyed))
        return None
