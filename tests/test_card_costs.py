"""Tests for the vendored Clash Royale elixir-cost catalog."""

from pyclashbot.bot.card_costs import get_card_elixir_cost


def test_base_evolution_and_hero_aliases_share_deployment_cost() -> None:
    assert get_card_elixir_cost("baby_dragon") == 4
    assert get_card_elixir_cost("evo_baby_dragon") == 4
    assert get_card_elixir_cost("hero_mini_pekka") == 4
    assert get_card_elixir_cost("hog") == 4


def test_unknown_card_cost_fails_closed() -> None:
    assert get_card_elixir_cost("future_unverified_card") is None


def test_spirit_empress_uses_the_form_selected_by_current_elixir() -> None:
    assert get_card_elixir_cost("spirit_empress", current_elixir=5) == 3
    assert get_card_elixir_cost("spirit_empress", current_elixir=6) == 6
