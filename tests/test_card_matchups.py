from pyclashbot.bot.card_matchups import (
    UNKNOWN_ENEMY,
    EnemyCardProfile,
    get_enemy_card_profile,
    get_preferred_counters,
)


def test_enemy_cards_map_to_tactical_archetypes() -> None:
    assert get_enemy_card_profile("balloon") == EnemyCardProfile("air", "air_tank")
    assert get_enemy_card_profile("Skeleton Army") == EnemyCardProfile("ground", "ground_swarm")
    assert get_enemy_card_profile("evo_battle_ram") == EnemyCardProfile("ground", "building_rusher")


def test_unknown_enemy_card_is_conservative() -> None:
    assert get_enemy_card_profile("future_card") == UNKNOWN_ENEMY
    assert get_enemy_card_profile(None) == UNKNOWN_ENEMY


def test_exact_counter_priorities_normalize_enemy_aliases() -> None:
    counters = get_preferred_counters("evo_skeleton_army")

    assert counters[:5] == ("wizard", "valkyrie", "baby_dragon", "arrows", "zap")


def test_unknown_enemy_has_no_fabricated_exact_counters() -> None:
    assert get_preferred_counters("future_card") == ()
    assert get_preferred_counters(None) == ()


def test_live_skeleton_barrel_never_uses_spawn_cleanup_spell_as_exact_counter() -> None:
    counters = get_preferred_counters("skeleton_barrel")

    assert counters[:4] == ("tesla", "musketeer", "wizard", "baby_dragon")
    assert "zap" not in counters
    assert "arrows" not in counters
