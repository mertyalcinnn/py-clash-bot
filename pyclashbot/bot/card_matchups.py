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

# Ordered preferences, not unconditional plays. Battle policy still enforces
# affordability, target compatibility, placement legality, and spell targets.
_PREFERRED_COUNTERS: dict[str, tuple[str, ...]] = {
    # Ground swarms.
    "skeleton_army": ("wizard", "valkyrie", "baby_dragon", "arrows", "zap", "bomber", "dark_prince"),
    "goblin_gang": ("valkyrie", "wizard", "baby_dragon", "arrows", "zap", "bomber", "dark_prince"),
    "barbarians": ("fireball", "wizard", "valkyrie", "baby_dragon", "bomber", "dark_prince"),
    "royal_recruits": ("wizard", "valkyrie", "baby_dragon", "fireball", "bomber"),
    # Air swarms.
    "bats": ("arrows", "zap", "wizard", "baby_dragon", "fire_cracker"),
    "minions": ("arrows", "wizard", "baby_dragon", "zap", "fire_cracker"),
    "minion_horde": ("arrows", "wizard", "baby_dragon", "fireball", "fire_cracker"),
    # Air tanks and building rushers.
    "balloon": ("inferno_tower", "tesla", "hunter", "musketeer", "mega_minion", "minions", "wizard"),
    "lava_hound": ("inferno_tower", "tesla", "hunter", "musketeer", "mega_minion", "minions"),
    "skeleton_barrel": ("tesla", "musketeer", "wizard", "baby_dragon", "hunter", "mega_minion", "minions"),
    # Ground tanks.
    "giant": ("inferno_tower", "mini_pekka", "pekka", "cannon", "tesla", "skeleton_army"),
    "goblin_giant": ("inferno_tower", "mini_pekka", "pekka", "tesla", "skeleton_army"),
    "golem": ("inferno_tower", "pekka", "mini_pekka", "tesla", "skeleton_army"),
    "electro_giant": ("pekka", "mini_pekka", "cannon", "tesla"),
    "mega_knight": ("inferno_tower", "pekka", "mini_pekka", "knight", "valkyrie"),
    "pekka": ("inferno_tower", "skeleton_army", "tombstone", "goblins"),
    # Fast building-targeting cards.
    "hog": ("cannon", "tesla", "inferno_tower", "mini_pekka", "tombstone"),
    "royal_hogs": ("bomb_tower", "valkyrie", "wizard", "cannon", "tesla"),
    "battle_ram": ("cannon", "tesla", "mini_pekka", "pekka", "barbarians"),
    "ram_rider": ("cannon", "tesla", "mini_pekka", "pekka"),
    "wall_breakers": ("bomb_tower", "cannon", "valkyrie", "arrows", "zap"),
    # Inferno/reset interactions.
    "inferno_dragon": ("electro_wizard", "zap", "zappies", "ice_wizard"),
    "inferno_tower": ("electro_wizard", "zap", "zappies"),
    # Ranged support.
    "wizard": ("fireball", "mini_pekka", "valkyrie", "dark_prince"),
    "witch": ("valkyrie", "wizard", "baby_dragon", "fireball", "dark_prince"),
    "musketeer": ("fireball", "mini_pekka", "valkyrie", "dark_prince"),
    "executioner": ("mini_pekka", "pekka", "valkyrie", "dark_prince"),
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


def get_preferred_counters(card_id: str | None) -> tuple[str, ...]:
    """Return reviewed exact-counter preferences for a normalized enemy card."""
    if not card_id:
        return ()
    return _PREFERRED_COUNTERS.get(normalize_card_id(card_id), ())


def get_exact_counter_rank(enemy_card_id: str | None, candidate_card_id: str) -> int | None:
    """Return zero-based exact-counter priority, or None when no exact match exists."""
    candidate = normalize_card_id(candidate_card_id)
    try:
        return get_preferred_counters(enemy_card_id).index(candidate)
    except ValueError:
        return None
