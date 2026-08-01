from pyclashbot.bot.card_matchups import UNKNOWN_ENEMY, EnemyCardProfile, get_enemy_card_profile


def test_enemy_cards_map_to_tactical_archetypes() -> None:
    assert get_enemy_card_profile("balloon") == EnemyCardProfile("air", "air_tank")
    assert get_enemy_card_profile("Skeleton Army") == EnemyCardProfile("ground", "ground_swarm")
    assert get_enemy_card_profile("evo_battle_ram") == EnemyCardProfile("ground", "building_rusher")


def test_unknown_enemy_card_is_conservative() -> None:
    assert get_enemy_card_profile("future_card") == UNKNOWN_ENEMY
    assert get_enemy_card_profile(None) == UNKNOWN_ENEMY
