"""Vendored deployment costs for card ids produced by hand recognition.

Base costs were audited against RoyaleAPI's static card data and current
Supercell release notes on 2026-08-02. Runtime decisions never depend on the
network; unknown ids deliberately return ``None``.
"""

_BASE_CARD_COSTS: dict[str, int] = {
    "archer_queen": 5,
    "archers": 3,
    "arrows": 3,
    "baby_dragon": 4,
    "balloon": 5,
    "bandit": 3,
    "barb_barrel": 2,
    "barb_hut": 6,
    "barbarians": 5,
    "bats": 2,
    "battle_healer": 4,
    "battle_ram": 4,
    "berserker": 2,
    "bomb_tower": 4,
    "bomber": 2,
    "boss_bandit": 6,
    "bowler": 5,
    "cannon": 3,
    "cannon_cart": 5,
    "clone": 3,
    "dark_prince": 4,
    "dart_goblin": 3,
    "earthquake": 3,
    "electro_dragon": 5,
    "electro_giant": 7,
    "electro_spirit": 1,
    "electro_wizard": 4,
    "elite_barbarians": 6,
    "elixir_collector": 6,
    "elixir_golem": 3,
    "executioner": 5,
    "fire_cracker": 3,
    "fire_spirit": 1,
    "fireball": 4,
    "fisherman": 3,
    "flying_machine": 4,
    "freeze": 4,
    "furnace": 4,
    "giant": 5,
    "giant_skeleton": 6,
    "gob_curse": 2,
    "goblin_barrel": 3,
    "goblin_cage": 4,
    "goblin_demolisher": 4,
    "goblin_drill": 4,
    "goblin_gang": 3,
    "goblin_giant": 6,
    "goblin_hut": 5,
    "goblin_machine": 5,
    "goblins": 2,
    "goblinstein": 5,
    "golden_knight": 4,
    "golem": 8,
    "graveyard": 5,
    "guards": 3,
    "heal_spirit": 1,
    "hog": 4,
    "hunter": 4,
    "ice_golem": 2,
    "ice_spirit": 1,
    "ice_wizard": 3,
    "inferno_dragon": 4,
    "inferno_tower": 5,
    "knight": 3,
    "lava_hound": 7,
    "lightning": 6,
    "little_prince": 3,
    "log": 2,
    "lumberjack": 4,
    "magic_archer": 4,
    "mega_knight": 7,
    "mega_minion": 3,
    "mighty_miner": 4,
    "miner": 3,
    "mini_pekka": 4,
    "minion_horde": 5,
    "minions": 3,
    "mirror": 1,
    "monk": 5,
    "mortar": 4,
    "mother_witch": 4,
    "musketeer": 4,
    "night_witch": 4,
    "pekka": 7,
    "phoenix": 4,
    "poison": 4,
    "prince": 5,
    "princess": 3,
    "rage": 2,
    "ram_rider": 5,
    "rascals": 5,
    "rocket": 6,
    "ronin": 5,
    "royal_delivery": 3,
    "royal_ghost": 3,
    "royal_giant": 6,
    "royal_hogs": 5,
    "royal_recruits": 7,
    "rune_giant": 4,
    "skeleton_army": 3,
    "skeleton_barrel": 3,
    "skeleton_dragons": 4,
    "skeleton_king": 4,
    "skeletons": 1,
    "snowball": 2,
    "sparky": 6,
    "spear_goblins": 2,
    "suspicious_bush": 2,
    "tesla": 4,
    "three_musketeers": 9,
    "tombstone": 3,
    "tornado": 3,
    "valkyrie": 4,
    "vines": 3,
    "void": 3,
    "wall_breakers": 2,
    "witch": 5,
    "wizard": 5,
    "xbow": 6,
    "zap": 2,
    "zappies": 4,
}

_HERO_BASE_IDS = {
    "hero_balloon": "balloon",
    "hero_barb_barrel": "barb_barrel",
    "hero_bowler": "bowler",
    "hero_dark_prince": "dark_prince",
    "hero_giant": "giant",
    "hero_goblins": "goblins",
    "hero_ice_golem": "ice_golem",
    "hero_knight": "knight",
    "hero_magic_archer": "magic_archer",
    "hero_mega_minion": "mega_minion",
    "hero_mini_pekka": "mini_pekka",
    "hero_musketeer": "musketeer",
    "hero_tombstone": "tombstone",
    "hero_wizard": "wizard",
}


def normalize_cost_card_id(card_id: str) -> str:
    """Return the base deployment id for evolution and hero hand-art aliases."""
    if card_id in _HERO_BASE_IDS:
        return _HERO_BASE_IDS[card_id]
    if card_id.startswith("evo_"):
        return card_id.removeprefix("evo_")
    return card_id


def get_card_elixir_cost(card_id: str, *, current_elixir: int | None = None) -> int | None:
    """Return deployment cost, or ``None`` when the id has not been verified.

    Spirit Empress is the sole dynamic-cost card: below six elixir it deploys
    the 3-elixir ground form; at six or more it becomes the 6-elixir air form.
    """
    normalized = normalize_cost_card_id(card_id)
    if normalized == "spirit_empress":
        return 6 if current_elixir is not None and current_elixir >= 6 else 3
    return _BASE_CARD_COSTS.get(normalized)
