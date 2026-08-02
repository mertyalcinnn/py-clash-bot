import numpy as np

from pyclashbot.bot.tower_detection import EnemyTowerTracker


def test_tower_change_requires_three_consecutive_frames() -> None:
    baseline = np.zeros((633, 419, 3), dtype=np.uint8)
    baseline[145:215, 80:150] = 120
    destroyed = baseline.copy()
    destroyed[145:215, 80:150] = 0
    tracker = EnemyTowerTracker(required_hits=3)
    tracker.reset(baseline)

    assert tracker.observe(destroyed) is None
    assert tracker.observe(destroyed) is None
    assert tracker.observe(destroyed) == "left"


def test_transient_tower_effect_does_not_mark_lane_destroyed() -> None:
    baseline = np.zeros((633, 419, 3), dtype=np.uint8)
    baseline[145:215, 270:340] = 120
    changed = baseline.copy()
    changed[145:215, 270:340] = 0
    tracker = EnemyTowerTracker(required_hits=3)
    tracker.reset(baseline)

    assert tracker.observe(changed) is None
    assert tracker.observe(baseline) is None
    assert tracker.observe(changed) is None
