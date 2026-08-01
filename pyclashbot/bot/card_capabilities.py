"""Conservative combat capabilities used by the tactical battle policy."""

from dataclasses import dataclass


@dataclass(frozen=True)
class CardCapabilities:
    """The targeting properties relevant to a defensive response."""

    targets_air: bool = False
    targets_ground: bool = False
    splash: bool = False
    defensive: bool = False
    anti_tank: bool = False
    reset: bool = False
    kite: bool = False


UNKNOWN_CAPABILITIES = CardCapabilities()

# This MVP intentionally lists only well-understood defensive answers. Missing
# cards are unsafe rather than guessed; aliases below inherit these base facts.
_CAPABILITIES: dict[str, CardCapabilities] = {
    # Ground-only answers.
    "barbarians": CardCapabilities(targets_ground=True, defensive=True),
    "bomb_tower": CardCapabilities(targets_ground=True, splash=True, defensive=True, kite=True),
    "bomber": CardCapabilities(targets_ground=True, splash=True, defensive=True),
    "cannon": CardCapabilities(targets_ground=True, defensive=True, anti_tank=True, kite=True),
    "dark_prince": CardCapabilities(targets_ground=True, splash=True, defensive=True),
    "goblins": CardCapabilities(targets_ground=True, defensive=True),
    "knight": CardCapabilities(targets_ground=True, defensive=True),
    "mini_pekka": CardCapabilities(targets_ground=True, defensive=True, anti_tank=True),
    "pekka": CardCapabilities(targets_ground=True, defensive=True, anti_tank=True),
    "skeleton_army": CardCapabilities(targets_ground=True, defensive=True),
    "tombstone": CardCapabilities(targets_ground=True, defensive=True),
    "valkyrie": CardCapabilities(targets_ground=True, splash=True, defensive=True),
    # Air and ground answers.
    "archers": CardCapabilities(targets_air=True, targets_ground=True, defensive=True),
    "arrows": CardCapabilities(targets_air=True, targets_ground=True, splash=True, defensive=True),
    "baby_dragon": CardCapabilities(targets_air=True, targets_ground=True, splash=True, defensive=True),
    "electro_wizard": CardCapabilities(targets_air=True, targets_ground=True, defensive=True, reset=True),
    "fireball": CardCapabilities(targets_air=True, targets_ground=True, splash=True, defensive=True),
    "fire_cracker": CardCapabilities(targets_air=True, targets_ground=True, splash=True, defensive=True),
    "hunter": CardCapabilities(targets_air=True, targets_ground=True, splash=True, defensive=True),
    "ice_wizard": CardCapabilities(targets_air=True, targets_ground=True, splash=True, defensive=True),
    "inferno_tower": CardCapabilities(
        targets_air=True,
        targets_ground=True,
        defensive=True,
        anti_tank=True,
        kite=True,
    ),
    "magic_archer": CardCapabilities(targets_air=True, targets_ground=True, splash=True, defensive=True),
    "mega_minion": CardCapabilities(targets_air=True, targets_ground=True, defensive=True),
    "minion_horde": CardCapabilities(targets_air=True, targets_ground=True, defensive=True),
    "minions": CardCapabilities(targets_air=True, targets_ground=True, defensive=True),
    "musketeer": CardCapabilities(targets_air=True, targets_ground=True, defensive=True),
    "phoenix": CardCapabilities(targets_air=True, targets_ground=True, defensive=True),
    "skeleton_dragons": CardCapabilities(targets_air=True, targets_ground=True, splash=True, defensive=True),
    "spear_goblins": CardCapabilities(targets_air=True, targets_ground=True, defensive=True),
    "tesla": CardCapabilities(targets_air=True, targets_ground=True, defensive=True, kite=True),
    "wizard": CardCapabilities(targets_air=True, targets_ground=True, splash=True, defensive=True),
    "zappies": CardCapabilities(targets_air=True, targets_ground=True, defensive=True, reset=True),
    "zap": CardCapabilities(
        targets_air=True,
        targets_ground=True,
        splash=True,
        defensive=True,
        reset=True,
    ),
}


def normalize_card_id(card_id: str) -> str:
    """Return a base card id for supported evolution/hero aliases."""
    normalized = card_id.strip().lower().replace("-", "_").replace(" ", "_")
    while normalized.startswith(("evo_", "hero_")):
        normalized = normalized.split("_", 1)[1]
    return normalized


def get_card_capabilities(card_id: str) -> CardCapabilities:
    """Look up a card safely; unknown cards have no assumed capabilities."""
    return _CAPABILITIES.get(normalize_card_id(card_id), UNKNOWN_CAPABILITIES)
