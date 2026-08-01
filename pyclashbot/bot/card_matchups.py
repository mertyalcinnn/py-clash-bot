"""Enemy-card threat taxonomy for explainable counter selection."""

from dataclasses import dataclass
from typing import Literal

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


@dataclass(frozen=True)
class EnemyCardProfile:
    kind: ThreatKind
    archetype: ThreatArchetype


UNKNOWN_ENEMY = EnemyCardProfile("unknown", "unknown")

_ENEMY_PROFILES: dict[str, EnemyCardProfile] = {
    "balloon": EnemyCardProfile("air", "air_tank"),
    "lava_hound": EnemyCardProfile("air", "air_tank"),
    "inferno_dragon": EnemyCardProfile("air", "inferno"),
    "bats": EnemyCardProfile("air", "air_swarm"),
    "minions": EnemyCardProfile("air", "air_swarm"),
    "minion_horde": EnemyCardProfile("air", "air_swarm"),
    "skeleton_dragons": EnemyCardProfile("air", "air_swarm"),
    "giant": EnemyCardProfile("ground", "ground_tank"),
    "goblin_giant": EnemyCardProfile("ground", "ground_tank"),
    "golem": EnemyCardProfile("ground", "ground_tank"),
    "electro_giant": EnemyCardProfile("ground", "ground_tank"),
    "pekka": EnemyCardProfile("ground", "ground_tank"),
    "mega_knight": EnemyCardProfile("ground", "ground_tank"),
    "hog": EnemyCardProfile("ground", "building_rusher"),
    "ram_rider": EnemyCardProfile("ground", "building_rusher"),
    "battle_ram": EnemyCardProfile("ground", "building_rusher"),
    "royal_hogs": EnemyCardProfile("ground", "building_rusher"),
    "skeleton_army": EnemyCardProfile("ground", "ground_swarm"),
    "goblin_gang": EnemyCardProfile("ground", "ground_swarm"),
    "barbarians": EnemyCardProfile("ground", "ground_swarm"),
    "inferno_tower": EnemyCardProfile("ground", "inferno"),
    "musketeer": EnemyCardProfile("ground", "ranged_support"),
    "wizard": EnemyCardProfile("ground", "ranged_support"),
    "witch": EnemyCardProfile("ground", "ranged_support"),
    "executioner": EnemyCardProfile("ground", "ranged_support"),
}


def normalize_card_id(card_id: str) -> str:
    normalized = card_id.strip().lower().replace("-", "_").replace(" ", "_")
    while normalized.startswith(("evo_", "hero_")):
        normalized = normalized.split("_", 1)[1]
    return normalized


def get_enemy_card_profile(card_id: str | None) -> EnemyCardProfile:
    if not card_id:
        return UNKNOWN_ENEMY
    return _ENEMY_PROFILES.get(normalize_card_id(card_id), UNKNOWN_ENEMY)
