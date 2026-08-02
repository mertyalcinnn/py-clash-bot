"""Conservative enemy-unit perception backed by local KataCR ONNX models."""

from collections import Counter, deque
from dataclasses import dataclass
from os import environ
from pathlib import Path
from typing import Literal, Protocol, Self

import numpy as np

from pyclashbot.detection.katacr_detector import KataCRDetector, UnitDetection
from pyclashbot.detection.motion_unit_detector import MotionAwareUnitDetector
from pyclashbot.utils.platform import get_app_data_dir

ThreatKind = Literal["air", "ground", "mixed", "unknown"]
ThreatArchetype = Literal[
    "air_swarm",
    "air_tank",
    "ground_swarm",
    "ground_tank",
    "building_rusher",
    "inferno",
    "ranged_support",
    "unknown",
]
Lane = Literal["left", "right"]

FRAME_SHAPE = (633, 419, 3)
OPPONENT_BELONG = 1
FRIENDLY_BELONG = 0
ARENA_MIN_Y = 45
ARENA_MAX_Y = 500
FRIENDLY_PUSH_MAX_Y = 360
DEFAULT_MODEL_SUBDIR = ("models", "katacr")
MOTION_BASE_CONFIDENCE_THRESHOLD = 0.30


class UnitDetector(Protocol):
    @property
    def available(self) -> bool: ...

    def detect(self, frame: np.ndarray) -> tuple[UnitDetection, ...]: ...


@dataclass(frozen=True)
class UnitThreatProfile:
    kind: ThreatKind
    archetype: ThreatArchetype = "unknown"
    enemy_card_id: str | None = None
    priority: int = 1


def _profile(
    kind: ThreatKind,
    archetype: ThreatArchetype = "unknown",
    enemy_card_id: str | None = None,
    priority: int = 1,
) -> UnitThreatProfile:
    return UnitThreatProfile(kind, archetype, enemy_card_id, priority)


# KataCR recognizes rendered units rather than deployments.  Exact card ids are
# supplied only when a unit uniquely identifies its source card; ambiguous
# spawned units still provide truthful combat type/archetype without inventing
# a card source.
UNIT_THREAT_PROFILES: dict[str, UnitThreatProfile] = {
    # Air threats.
    "bat": _profile("air", "air_swarm"),
    "bat-evolution": _profile("air", "air_swarm"),
    "minion": _profile("air", "air_swarm"),
    "lava-pup": _profile("air", "air_swarm"),
    "skeleton-dragon": _profile("air", "air_swarm", "skeleton_dragons"),
    "baby-dragon": _profile("air", "ranged_support", "baby_dragon"),
    "electro-dragon": _profile("air", "ranged_support", "electro_dragon"),
    "flying-machine": _profile("air", "ranged_support", "flying_machine"),
    "mega-minion": _profile("air", "unknown", "mega_minion"),
    "phoenix-big": _profile("air", "unknown", "phoenix"),
    "phoenix-small": _profile("air", "unknown", "phoenix"),
    "inferno-dragon": _profile("air", "inferno", "inferno_dragon", 4),
    "balloon": _profile("air", "air_tank", "balloon", 5),
    "lava-hound": _profile("air", "air_tank", "lava_hound", 5),
    "skeleton-barrel": _profile("air", "building_rusher", "skeleton_barrel", 4),
    # Ground swarm and small units. Ambiguous spawned bodies omit card ids.
    "skeleton": _profile("ground", "ground_swarm"),
    "skeleton-evolution": _profile("ground", "ground_swarm", "evo_skeletons"),
    "goblin": _profile("ground", "ground_swarm"),
    "spear-goblin": _profile("ground", "ground_swarm"),
    "barbarian": _profile("ground", "ground_swarm"),
    "barbarian-evolution": _profile("ground", "ground_swarm", "evo_barbarians"),
    "guard": _profile("ground", "ground_swarm", "guards"),
    "royal-recruit": _profile("ground", "ground_swarm", "royal_recruits"),
    "royal-recruit-evolution": _profile("ground", "ground_swarm", "evo_royal_recruits"),
    "rascal-boy": _profile("ground", "ground_swarm"),
    "rascal-girl": _profile("ground", "ground_swarm"),
    # Building-targeting win conditions.
    "hog-rider": _profile("ground", "building_rusher", "hog", 5),
    "royal-hog": _profile("ground", "building_rusher", "royal_hogs", 4),
    "battle-ram": _profile("ground", "building_rusher", "battle_ram", 5),
    "battle-ram-evolution": _profile("ground", "building_rusher", "evo_battle_ram", 5),
    "ram-rider": _profile("ground", "building_rusher", "ram_rider", 5),
    "wall-breaker": _profile("ground", "building_rusher", "wall_breakers", 4),
    "wall-breaker-evolution": _profile("ground", "building_rusher", "evo_wall_breakers", 4),
    "goblin-drill": _profile("ground", "building_rusher", "goblin_drill", 4),
    # Tanks and tank killers.
    "elixir-golem-big": _profile("ground", "ground_tank", "elixir_golem", 4),
    "elixir-golem-mid": _profile("ground", "ground_tank", "elixir_golem", 3),
    "elixir-golem-small": _profile("ground", "ground_swarm", "elixir_golem"),
    "giant": _profile("ground", "ground_tank", "giant", 5),
    "giant-skeleton": _profile("ground", "ground_tank", "giant_skeleton", 5),
    "goblin-giant": _profile("ground", "ground_tank", "goblin_giant", 5),
    "golem": _profile("ground", "ground_tank", "golem", 5),
    "golemite": _profile("ground", "ground_tank", "golem", 3),
    "electro-giant": _profile("ground", "ground_tank", "electro_giant", 5),
    "mega-knight": _profile("ground", "ground_tank", "mega_knight", 5),
    "pekka": _profile("ground", "ground_tank", "pekka", 5),
    "royal-giant": _profile("ground", "ground_tank", "royal_giant", 5),
    "royal-giant-evolution": _profile("ground", "ground_tank", "evo_royal_giant", 5),
    # Ranged/support bodies.
    "archer": _profile("ground", "ranged_support"),
    "archer-evolution": _profile("ground", "ranged_support", "evo_archers"),
    "archer-queen": _profile("ground", "ranged_support", "archer_queen"),
    "bomber": _profile("ground", "ranged_support", "bomber"),
    "bomber-evolution": _profile("ground", "ranged_support", "evo_bomber"),
    "bowler": _profile("ground", "ranged_support", "bowler"),
    "dart-goblin": _profile("ground", "ranged_support", "dart_goblin"),
    "electro-wizard": _profile("ground", "ranged_support", "electro_wizard"),
    "executioner": _profile("ground", "ranged_support", "executioner"),
    "firecracker": _profile("ground", "ranged_support", "fire_cracker"),
    "firecracker-evolution": _profile("ground", "ranged_support", "evo_fire_cracker"),
    "hunter": _profile("ground", "ranged_support", "hunter"),
    "ice-wizard": _profile("ground", "ranged_support", "ice_wizard"),
    "little-prince": _profile("ground", "ranged_support", "little_prince"),
    "magic-archer": _profile("ground", "ranged_support", "magic_archer"),
    "mother-witch": _profile("ground", "ranged_support", "mother_witch"),
    "musketeer": _profile("ground", "ranged_support"),
    "princess": _profile("ground", "ranged_support", "princess"),
    "witch": _profile("ground", "ranged_support", "witch"),
    "wizard": _profile("ground", "ranged_support", "wizard"),
    "zappy": _profile("ground", "ranged_support"),
    # Other known ground combatants. Their kind is useful even when no narrow
    # counter archetype is asserted.
    **{
        label: _profile("ground", enemy_card_id=card_id)
        for label, card_id in {
            "bandit": "bandit",
            "battle-healer": "battle_healer",
            "cannon-cart": "cannon_cart",
            "dark-prince": "dark_prince",
            "elite-barbarian": "elite_barbarians",
            "fire-spirit": "fire_spirit",
            "fisherman": "fisherman",
            "goblin-brawler": "goblin_cage",
            "golden-knight": "golden_knight",
            "heal-spirit": "heal_spirit",
            "ice-golem": "ice_golem",
            "ice-spirit": "ice_spirit",
            "ice-spirit-evolution": "evo_ice_spirit",
            "knight": "knight",
            "knight-evolution": "evo_knight",
            "lumberjack": "lumberjack",
            "mighty-miner": "mighty_miner",
            "miner": "miner",
            "mini-pekka": "mini_pekka",
            "monk": "monk",
            "night-witch": "night_witch",
            "prince": "prince",
            "royal-ghost": "royal_ghost",
            "royal-guardian": "little_prince",
            "skeleton-king": "skeleton_king",
            "valkyrie": "valkyrie",
            "valkyrie-evolution": "evo_valkyrie",
        }.items()
    },
}


@dataclass(frozen=True)
class LaneThreat:
    """Temporally confirmed threat classification for one arena lane."""

    kind: ThreatKind
    confidence: float
    reason: str | None = None
    archetype: ThreatArchetype = "unknown"
    enemy_card_id: str | None = None
    unit_label: str | None = None
    target_position: tuple[int, int] | None = None

    @classmethod
    def unknown(cls, reason: str) -> Self:
        return cls(kind="unknown", confidence=0.0, reason=reason)


@dataclass(frozen=True)
class ThreatObservation:
    left: LaneThreat
    right: LaneThreat
    friendly_left_strength: int = 0
    friendly_right_strength: int = 0

    @classmethod
    def unknown(cls, reason: str) -> Self:
        threat = LaneThreat.unknown(reason)
        return cls(left=threat, right=threat)


@dataclass(frozen=True)
class _Candidate:
    threat: LaneThreat
    priority: int

    @property
    def key(self) -> tuple[object, ...]:
        return (
            self.threat.kind,
            self.threat.archetype,
            self.threat.enemy_card_id,
            self.threat.unit_label,
        )


class ThreatDetector:
    """Convert local KataCR unit detections into stable lane threats."""

    def __init__(
        self,
        model_dir: str | Path | None,
        *,
        history_size: int = 3,
        required_hits: int = 2,
    ) -> None:
        raw_detector = KataCRDetector(model_dir, confidence_threshold=MOTION_BASE_CONFIDENCE_THRESHOLD)
        self._detector: UnitDetector = MotionAwareUnitDetector(raw_detector)
        self.history_size = history_size
        self.required_hits = required_hits
        self.reset()

    @classmethod
    def from_environment(cls) -> Self:
        configured = environ.get("PYCLASHBOT_KATACR_MODEL_DIR")
        model_dir = (
            Path(configured).expanduser()
            if configured
            else Path(get_app_data_dir("py-clash-bot")).joinpath(*DEFAULT_MODEL_SUBDIR)
        )
        return cls(model_dir)

    @classmethod
    def from_detector(
        cls,
        detector: UnitDetector,
        *,
        history_size: int = 3,
        required_hits: int = 2,
    ) -> Self:
        instance = cls(None, history_size=history_size, required_hits=required_hits)
        instance._detector = detector
        return instance

    def reset(self) -> None:
        reset_detector = getattr(self._detector, "reset", None)
        if callable(reset_detector):
            reset_detector()
        self._history: dict[Lane, deque[_Candidate | None]] = {
            "left": deque(maxlen=self.history_size),
            "right": deque(maxlen=self.history_size),
        }

    def detect(self, frame: np.ndarray) -> ThreatObservation:
        if not isinstance(frame, np.ndarray) or frame.shape != FRAME_SHAPE or frame.dtype != np.uint8:
            return ThreatObservation.unknown("invalid frame")
        if not self._detector.available:
            return ThreatObservation.unknown("model unavailable")

        detections = self._detector.detect(frame)
        lane_units: dict[Lane, list[tuple[UnitDetection, UnitThreatProfile]]] = {"left": [], "right": []}
        friendly_strength: dict[Lane, int] = {"left": 0, "right": 0}
        midpoint = frame.shape[1] / 2
        for detection in detections:
            center_x = (detection.box[0] + detection.box[2]) / 2
            center_y = (detection.box[1] + detection.box[3]) / 2
            profile = UNIT_THREAT_PROFILES.get(detection.label)
            if profile is None or not (ARENA_MIN_Y <= center_y <= ARENA_MAX_Y):
                continue
            lane: Lane = "left" if center_x < midpoint else "right"
            if detection.belong == OPPONENT_BELONG:
                lane_units[lane].append((detection, profile))
            elif detection.belong == FRIENDLY_BELONG and center_y <= FRIENDLY_PUSH_MAX_Y:
                friendly_strength[lane] += 1

        return ThreatObservation(
            left=self._observe_lane("left", lane_units["left"]),
            right=self._observe_lane("right", lane_units["right"]),
            friendly_left_strength=friendly_strength["left"],
            friendly_right_strength=friendly_strength["right"],
        )

    def _observe_lane(
        self,
        lane: Lane,
        units: list[tuple[UnitDetection, UnitThreatProfile]],
    ) -> LaneThreat:
        candidate = self._build_candidate(units)
        history = self._history[lane]
        history.append(candidate)

        counts = Counter(item.key for item in history if item is not None)
        confirmed_keys = {key for key, count in counts.items() if count >= self.required_hits}
        if confirmed_keys:
            confirmed = max(
                (item for item in history if item is not None and item.key in confirmed_keys),
                key=lambda item: (item.priority, item.threat.confidence),
            )
            return confirmed.threat
        if candidate is not None:
            return LaneThreat.unknown("pending confirmation")
        return LaneThreat.unknown("no supported enemy")

    @staticmethod
    def _build_candidate(units: list[tuple[UnitDetection, UnitThreatProfile]]) -> _Candidate | None:
        if not units:
            return None
        detection, profile = max(units, key=lambda item: (item[1].priority, item[0].confidence))
        kinds = {unit_profile.kind for _, unit_profile in units}
        kind: ThreatKind = "mixed" if len(kinds) > 1 else profile.kind
        inferred_card_id = ThreatDetector._infer_group_card(units) if kind != "mixed" else None
        center_x = round(sum((unit.box[0] + unit.box[2]) / 2 for unit, _ in units) / len(units))
        center_y = round(sum((unit.box[1] + unit.box[3]) / 2 for unit, _ in units) / len(units))
        return _Candidate(
            threat=LaneThreat(
                kind=kind,
                confidence=detection.confidence,
                archetype=profile.archetype,
                enemy_card_id=inferred_card_id or (profile.enemy_card_id if kind != "mixed" else None),
                unit_label=detection.label,
                target_position=(center_x, center_y),
            ),
            priority=profile.priority,
        )

    @staticmethod
    def _infer_group_card(units: list[tuple[UnitDetection, UnitThreatProfile]]) -> str | None:
        labels = Counter(detection.label for detection, _ in units)
        if labels["skeleton"] + labels["skeleton-evolution"] >= 6:
            return "skeleton_army"
        if labels["minion"] >= 5:
            return "minion_horde"
        if labels["barbarian"] + labels["barbarian-evolution"] >= 4:
            return "barbarians"
        if labels["royal-hog"] >= 3:
            return "royal_hogs"
        if labels["bat"] + labels["bat-evolution"] >= 4:
            return "bats"
        return None
