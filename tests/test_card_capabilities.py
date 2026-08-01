from pyclashbot.bot.card_capabilities import (
    UNKNOWN_CAPABILITIES,
    CardCapabilities,
    get_card_capabilities,
    normalize_card_id,
)


def test_capabilities_are_immutable() -> None:
    capabilities = get_card_capabilities("tesla")

    assert capabilities == CardCapabilities(
        targets_air=True,
        targets_ground=True,
        defensive=True,
        kite=True,
    )
    with pytest.raises(FrozenInstanceError):
        setattr(capabilities, "targets_air", False)


def test_evolution_and_hero_aliases_inherit_base_capabilities() -> None:
    assert get_card_capabilities("evo_cannon") == get_card_capabilities("cannon")
    assert get_card_capabilities("hero_musketeer") == get_card_capabilities("musketeer")
    assert normalize_card_id("Evo-Hero-Musketeer") == "musketeer"


def test_unknown_card_is_conservative() -> None:
    assert get_card_capabilities("future_unverified_card") == UNKNOWN_CAPABILITIES
    assert not UNKNOWN_CAPABILITIES.targets_air
    assert not UNKNOWN_CAPABILITIES.targets_ground
    assert not UNKNOWN_CAPABILITIES.defensive


from dataclasses import FrozenInstanceError

import pytest
