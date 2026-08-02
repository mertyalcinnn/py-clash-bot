import numpy
import pytest

from pyclashbot.bot import card_detection as cd
from pyclashbot.bot import fight
from pyclashbot.bot.battle_policy import (
    PRESSURE_ACTIVITY_THRESHOLD,
    BattleObservation,
    CardCandidate,
    CardRole,
    Lane,
    PolicyState,
    ThreatArchetype,
    ThreatKind,
    choose_action,
)
from pyclashbot.bot.card_costs import get_card_elixir_cost
from pyclashbot.bot.threat_detection import LaneThreat, ThreatObservation


def _card(slot: int, card_id: str, role: CardRole) -> CardCandidate:
    return CardCandidate(
        slot=slot,
        card_id=card_id,
        card_group=role,
        role=role,
        elixir_cost=get_card_elixir_cost(card_id),
    )


def _observation(
    *cards: CardCandidate,
    elapsed_s: float = 45,
    left_activity: float = 0,
    right_activity: float = 0,
    threat_kind: ThreatKind = "ground",
    threat_archetype: ThreatArchetype = "unknown",
    enemy_card_id: str | None = None,
    detected_threat_lane: Lane | None = None,
    current_elixir: int = 10,
    friendly_push_lane: Lane | None = None,
    friendly_push_strength: int = 0,
    threat_target_position: tuple[int, int] | None = None,
    destroyed_enemy_lane: Lane | None = None,
) -> BattleObservation:
    return BattleObservation(
        elapsed_s=elapsed_s,
        left_activity=left_activity,
        right_activity=right_activity,
        candidates=cards,
        threat_kind=threat_kind,
        threat_archetype=threat_archetype,
        enemy_card_id=enemy_card_id,
        detected_threat_lane=detected_threat_lane,
        current_elixir=current_elixir,
        friendly_push_lane=friendly_push_lane,
        friendly_push_strength=friendly_push_strength,
        threat_target_position=threat_target_position,
        destroyed_enemy_lane=destroyed_enemy_lane,
    )


def test_emergency_defense_uses_zero_reserve() -> None:
    observation = _observation(
        _card(0, "barbarians", "defense"),
        left_activity=9_000,
        current_elixir=5,
    )

    decision = choose_action(observation, PolicyState())

    assert decision.action.intent == "defend"
    assert decision.action.card is not None
    assert decision.action.card.card_id == "barbarians"


def test_spell_defense_requires_a_confirmed_unit_target() -> None:
    zap = CardCandidate(0, "zap", "reactive_spell", "defense", get_card_elixir_cost("zap"))
    observation = _observation(
        zap,
        left_activity=9_000,
        threat_kind="ground",
    )

    decision = choose_action(observation, PolicyState())

    assert decision.action.intent == "hold"


def test_spell_defense_carries_confirmed_unit_target() -> None:
    zap = CardCandidate(0, "zap", "reactive_spell", "defense", get_card_elixir_cost("zap"))
    observation = _observation(
        zap,
        detected_threat_lane="left",
        threat_kind="ground",
        threat_target_position=(104, 307),
    )

    decision = choose_action(observation, PolicyState())

    assert decision.action.intent == "defend"
    assert decision.action.target_position == (104, 307)


def test_friendly_push_is_supported_on_its_lane_with_two_elixir_reserve() -> None:
    observation = _observation(
        _card(1, "musketeer", "support"),
        current_elixir=6,
        friendly_push_lane="right",
        friendly_push_strength=2,
    )

    decision = choose_action(observation, PolicyState())

    assert decision.action.intent == "support"
    assert decision.action.card is observation.candidates[0]
    assert decision.action.lane == "right"


def test_friendly_push_support_holds_when_two_elixir_reserve_would_be_broken() -> None:
    observation = _observation(
        _card(1, "musketeer", "support"),
        current_elixir=5,
        friendly_push_lane="left",
        friendly_push_strength=1,
    )

    decision = choose_action(observation, PolicyState())

    assert decision.action.intent == "hold"
    assert "2 elixir reserve" in decision.action.reason


def test_quiet_offense_requires_three_elixir_reserve() -> None:
    affordable = _observation(_card(1, "hog", "push"), elapsed_s=120, current_elixir=7)
    too_early = _observation(_card(1, "hog", "push"), elapsed_s=120, current_elixir=6)

    assert choose_action(affordable, PolicyState()).action.intent == "push"
    held = choose_action(too_early, PolicyState()).action
    assert held.intent == "hold"
    assert "3 elixir reserve" in held.reason


def test_quiet_high_elixir_prioritizes_giant_over_support_and_generic_push() -> None:
    giant = CardCandidate(2, "giant", "tank_back", "push", get_card_elixir_cost("giant"))
    archers = CardCandidate(0, "archers", "back_support", "support", get_card_elixir_cost("archers"))
    knight = CardCandidate(1, "knight", "bridge_line", "push", get_card_elixir_cost("knight"))
    observation = _observation(archers, knight, giant, current_elixir=8, elapsed_s=45)

    decision = choose_action(observation, PolicyState())

    assert decision.action.intent == "push"
    assert decision.action.card is giant
    assert decision.action.lane == "left"
    assert "Giant push from the back" in decision.action.reason
    assert decision.next_state.pending_support_lane == "left"


def test_giant_push_is_followed_by_affordable_support_on_the_same_lane() -> None:
    musketeer = CardCandidate(0, "musketeer", "back_support", "support", get_card_elixir_cost("musketeer"))
    observation = _observation(musketeer, current_elixir=6, elapsed_s=46)
    state = PolicyState(last_lane="left", pending_support_lane="left")

    decision = choose_action(observation, state)

    assert decision.action.intent == "support"
    assert decision.action.card is musketeer
    assert decision.action.lane == "left"
    assert decision.next_state.pending_support_lane is None


def test_quiet_state_reserves_knight_and_mini_pekka_for_defense_or_counter_push() -> None:
    observation = _observation(
        CardCandidate(0, "knight", "bridge_line", "push", get_card_elixir_cost("knight")),
        CardCandidate(1, "mini_pekka", "bridge_line", "push", get_card_elixir_cost("mini_pekka")),
        current_elixir=10,
        elapsed_s=120,
    )

    decision = choose_action(observation, PolicyState())

    assert decision.action.intent == "hold"
    assert decision.action.card is None


def test_pressure_selects_available_defense_on_threatened_lane() -> None:
    observation = _observation(
        _card(0, "musketeer", "support"),
        _card(2, "cannon", "defense"),
        left_activity=9_000,
        right_activity=1_000,
    )

    decision = choose_action(observation, PolicyState())

    assert decision.action.intent == "defend"
    assert decision.action.card == observation.candidates[1]
    assert decision.action.lane == "left"


def test_mirrored_pressure_selects_mirrored_defense() -> None:
    observation = _observation(
        _card(0, "musketeer", "support"),
        _card(2, "cannon", "defense"),
        left_activity=1_000,
        right_activity=9_000,
    )

    decision = choose_action(observation, PolicyState())

    assert decision.action.intent == "defend"
    assert decision.action.card == observation.candidates[1]
    assert decision.action.lane == "right"


def test_pressure_without_defensive_card_holds() -> None:
    observation = _observation(
        _card(1, "hog", "push"),
        _card(3, "giant", "support"),
        left_activity=8_000,
        right_activity=500,
    )

    decision = choose_action(observation, PolicyState())

    assert decision.action.intent == "hold"
    assert decision.action.card is None
    assert decision.action.lane == "left"


@pytest.mark.parametrize(
    ("threat_kind", "expected_card"),
    [
        ("air", "musketeer"),
        ("ground", "cannon"),
        ("mixed", "musketeer"),
        ("unknown", "musketeer"),
    ],
)
def test_pressure_selects_only_target_compatible_defense(threat_kind: ThreatKind, expected_card: str) -> None:
    observation = _observation(
        _card(0, "cannon", "defense"),
        _card(1, "musketeer", "support"),
        left_activity=9_000,
        threat_kind=threat_kind,
    )

    decision = choose_action(observation, PolicyState())

    assert decision.action.intent == "defend"
    assert decision.action.card is not None
    assert decision.action.card.card_id == expected_card


def test_confirmed_model_lane_overrides_noisy_activity_lane() -> None:
    observation = _observation(
        _card(1, "tesla", "defense"),
        left_activity=9_000,
        right_activity=500,
        threat_kind="air",
        threat_archetype="air_tank",
        enemy_card_id="balloon",
        detected_threat_lane="right",
    )

    decision = choose_action(observation, PolicyState())

    assert decision.action.intent == "defend"
    assert decision.action.lane == "right"
    assert decision.action.card is not None
    assert decision.action.card.card_id == "tesla"


@pytest.mark.parametrize("threat_kind", ["air", "mixed"])
def test_incompatible_or_unverified_cards_hold_under_pressure(threat_kind: ThreatKind) -> None:
    observation = _observation(
        _card(0, "cannon", "defense"),
        _card(1, "unverified_card", "defense"),
        left_activity=9_000,
        threat_kind=threat_kind,
    )

    decision = choose_action(observation, PolicyState())

    assert decision.action.intent == "hold"
    assert decision.action.card is None
    assert decision.next_state.previous_threatened_lane is None


@pytest.mark.parametrize(
    ("threat_kind", "threat_archetype", "cards", "expected_card"),
    [
        ("air", "air_swarm", ((0, "mega_minion", "support"), (1, "baby_dragon", "support")), "baby_dragon"),
        ("ground", "ground_swarm", ((0, "mini_pekka", "defense"), (1, "valkyrie", "defense")), "valkyrie"),
        ("ground", "ground_tank", ((0, "valkyrie", "defense"), (1, "mini_pekka", "defense")), "mini_pekka"),
        ("ground", "building_rusher", ((0, "mini_pekka", "defense"), (1, "cannon", "defense")), "cannon"),
        ("mixed", "inferno", ((0, "musketeer", "support"), (1, "electro_wizard", "support")), "electro_wizard"),
    ],
)
def test_threat_archetype_prefers_its_explicit_counter(
    threat_kind: ThreatKind,
    threat_archetype: ThreatArchetype,
    cards: tuple[tuple[int, str, CardRole], ...],
    expected_card: str,
) -> None:
    observation = _observation(
        *(_card(slot, card_id, role) for slot, card_id, role in cards),
        left_activity=9_000,
        threat_kind=threat_kind,
        threat_archetype=threat_archetype,
    )

    decision = choose_action(observation, PolicyState())

    assert decision.action.intent == "defend"
    assert decision.action.card is not None
    assert decision.action.card.card_id == expected_card


def test_detected_enemy_card_drives_counter_without_separate_threat_labels() -> None:
    observation = _observation(
        _card(0, "mega_minion", "support"),
        _card(1, "baby_dragon", "support"),
        left_activity=9_000,
        threat_kind="unknown",
        enemy_card_id="minion_horde",
    )

    decision = choose_action(observation, PolicyState())

    assert decision.action.intent == "defend"
    assert decision.action.card is not None
    assert decision.action.card.card_id == "baby_dragon"
    assert "air/air_swarm" in decision.action.reason


def test_skeleton_army_prefers_wizard_as_exact_counter_over_zap() -> None:
    observation = _observation(
        CardCandidate(0, "zap", "reactive_spell", "defense", get_card_elixir_cost("zap")),
        CardCandidate(1, "wizard", "back_support", "support", get_card_elixir_cost("wizard")),
        detected_threat_lane="left",
        enemy_card_id="skeleton_army",
        threat_target_position=(110, 310),
        current_elixir=7,
    )

    decision = choose_action(observation, PolicyState())

    assert decision.action.card is not None
    assert decision.action.card.card_id == "wizard"
    assert "exact counter" in decision.action.reason


def test_exact_counter_falls_to_affordable_option_without_waiting() -> None:
    observation = _observation(
        CardCandidate(0, "zap", "reactive_spell", "defense", get_card_elixir_cost("zap")),
        CardCandidate(1, "wizard", "back_support", "support", get_card_elixir_cost("wizard")),
        detected_threat_lane="left",
        enemy_card_id="skeleton_army",
        threat_target_position=(110, 310),
        current_elixir=2,
    )

    decision = choose_action(observation, PolicyState())

    assert decision.action.card is not None
    assert decision.action.card.card_id == "zap"


def test_balloon_prefers_tesla_over_generic_splash_defender() -> None:
    observation = _observation(
        _card(0, "wizard", "support"),
        _card(1, "tesla", "defense"),
        detected_threat_lane="right",
        enemy_card_id="balloon",
        current_elixir=5,
    )

    decision = choose_action(observation, PolicyState())

    assert decision.action.card is not None
    assert decision.action.card.card_id == "tesla"
    assert "exact counter" in decision.action.reason


def test_cleared_pressure_transitions_to_counter_push() -> None:
    pressure = _observation(
        _card(0, "cannon", "defense"),
        left_activity=8_000,
        right_activity=500,
    )
    defended = choose_action(pressure, PolicyState())
    cleared = _observation(
        _card(1, "hog", "push"),
        _card(2, "musketeer", "support"),
        left_activity=200,
        right_activity=300,
    )

    decision = choose_action(cleared, defended.next_state)

    assert decision.action.intent == "counter_push"
    assert decision.action.card == cleared.candidates[0]
    assert decision.action.lane == "left"


def test_quiet_single_elixir_phase_prefers_support() -> None:
    observation = _observation(
        _card(0, "cannon", "defense"),
        _card(1, "hog", "push"),
        _card(2, "musketeer", "support"),
        elapsed_s=45,
    )

    decision = choose_action(observation, PolicyState())

    assert decision.action.intent == "support"
    assert decision.action.card == observation.candidates[2]


def test_battle_healer_never_initiates_a_quiet_push() -> None:
    observation = _observation(
        _card(0, "battle_healer", "support"),
        elapsed_s=45,
        current_elixir=10,
    )

    decision = choose_action(observation, PolicyState())

    assert decision.action.intent == "hold"
    assert decision.action.card is None


def test_battle_healer_can_support_an_existing_friendly_push() -> None:
    healer = _card(0, "battle_healer", "support")
    observation = _observation(
        healer,
        current_elixir=6,
        friendly_push_lane="left",
        friendly_push_strength=1,
    )

    decision = choose_action(observation, PolicyState())

    assert decision.action.intent == "support"
    assert decision.action.card is healer
    assert decision.action.lane == "left"


def test_quiet_double_elixir_phase_prefers_push() -> None:
    observation = _observation(
        _card(0, "cannon", "defense"),
        _card(1, "hog", "push"),
        _card(2, "musketeer", "support"),
        elapsed_s=120,
    )

    decision = choose_action(observation, PolicyState())

    assert decision.action.intent == "push"
    assert decision.action.card == observation.candidates[1]


def test_destroyed_tower_lane_gets_advanced_king_pressure_with_elixir_advantage() -> None:
    hog = CardCandidate(
        slot=1,
        card_id="hog",
        card_group="bridge_rush",
        role="push",
        elixir_cost=get_card_elixir_cost("hog"),
    )
    observation = _observation(
        hog,
        elapsed_s=120,
        current_elixir=8,
        destroyed_enemy_lane="left",
    )

    decision = choose_action(observation, PolicyState())

    assert decision.action.intent == "push"
    assert decision.action.lane == "left"
    assert decision.action.advanced_placement is True


def test_destroyed_tower_never_moves_back_support_into_enemy_pocket() -> None:
    barbarian_hut = CardCandidate(
        slot=1,
        card_id="barb_hut",
        card_group="back_support",
        role="support",
        elixir_cost=get_card_elixir_cost("barb_hut"),
    )
    observation = _observation(
        barbarian_hut,
        elapsed_s=45,
        current_elixir=10,
        destroyed_enemy_lane="left",
    )

    decision = choose_action(observation, PolicyState())

    assert decision.action.intent == "support"
    assert decision.action.advanced_placement is False


def test_destroyed_tower_strategy_targets_intact_tower_without_elixir_advantage() -> None:
    observation = _observation(
        _card(1, "hog", "push"),
        elapsed_s=120,
        current_elixir=7,
        destroyed_enemy_lane="left",
    )

    decision = choose_action(observation, PolicyState())

    assert decision.action.intent == "push"
    assert decision.action.lane == "right"
    assert decision.action.advanced_placement is False


def test_unknown_pressure_requires_air_and_ground_defender() -> None:
    observation = _observation(
        _card(0, "cannon", "defense"),
        _card(1, "musketeer", "support"),
        left_activity=9_000,
        threat_kind="unknown",
    )

    decision = choose_action(observation, PolicyState())

    assert decision.action.intent == "defend"
    assert decision.action.card is observation.candidates[1]


def test_selection_never_reuses_a_card_missing_from_mutated_hand() -> None:
    previous_state = PolicyState(recent_slots=(0, 1, 2), last_lane="left")
    observation = _observation(_card(3, "musketeer", "support"))

    decision = choose_action(observation, previous_state)

    assert decision.action.card == observation.candidates[0]
    assert decision.action.card is not None
    assert decision.action.card.slot == 3


def test_tie_break_is_deterministic_and_fresh_state_resets_history() -> None:
    observation = _observation(
        _card(3, "tesla", "defense"),
        _card(1, "cannon", "defense"),
        left_activity=9_000,
        right_activity=500,
    )

    first = choose_action(observation, PolicyState())
    repeated = choose_action(observation, PolicyState())
    with_history = choose_action(observation, first.next_state)

    assert first.action.card == observation.candidates[1]
    assert repeated.action.card == first.action.card
    assert with_history.action.card == observation.candidates[0]


def test_capture_observation_fingerprints_every_available_slot(monkeypatch) -> None:
    card_ids = {1: "cannon", 3: "hog"}
    frame = numpy.zeros((633, 419, 3), dtype=numpy.uint8)
    detected_frames = []
    monkeypatch.setattr(cd, "battle_iar", frame)
    monkeypatch.setattr(cd, "check_which_cards_are_available", lambda emulator: [1, 3])
    monkeypatch.setattr(cd, "identify_hand_cards", lambda emulator, slot: card_ids[slot])
    monkeypatch.setattr(cd, "get_lane_activity", lambda: (8_500.0, 900.0))
    monkeypatch.setattr(
        cd.THREAT_DETECTOR,
        "detect",
        lambda observed_frame: (
            detected_frames.append(observed_frame)
            or ThreatObservation(
                left=LaneThreat("air", 0.9, archetype="air_tank", enemy_card_id="balloon"),
                right=LaneThreat.unknown("no supported enemy"),
                friendly_right_strength=2,
            )
        ),
    )
    monkeypatch.setattr(cd, "count_elixir_in_frame", lambda observed_frame: 6)
    monkeypatch.setattr(cd.ENEMY_TOWER_TRACKER, "observe", lambda observed_frame: "right")

    observation = cd.capture_battle_observation(object(), elapsed_s=32)

    assert observation.left_activity == 8_500
    assert observation.right_activity == 900
    assert observation.threat_kind == "air"
    assert observation.threat_archetype == "air_tank"
    assert observation.enemy_card_id == "balloon"
    assert observation.detected_threat_lane == "left"
    assert observation.current_elixir == 6
    assert observation.friendly_push_lane == "right"
    assert observation.friendly_push_strength == 2
    assert observation.threat_target_position is None
    assert observation.destroyed_enemy_lane == "right"
    assert len(detected_frames) == 1
    assert detected_frames[0] is frame
    assert [(card.slot, card.card_id, card.role, card.elixir_cost) for card in observation.candidates] == [
        (1, "cannon", "defense", 3),
        (3, "hog", "push", 4),
    ]


def _lane_metric(
    monkeypatch: pytest.MonkeyPatch,
    *,
    left_delta: int = 0,
    right_delta: int = 0,
) -> tuple[float, float]:
    baseline = numpy.full((633, 419, 3), 100, dtype=numpy.uint8)
    battle = baseline.copy()
    for (x, y), delta in zip(cd.bridge_pixel, (left_delta, right_delta), strict=True):
        battle[y : y + 175, x : x + 40] -= delta

    monkeypatch.setattr(cd, "bridge_iar", baseline)
    monkeypatch.setattr(cd, "battle_iar", battle)
    return cd.get_lane_activity()


@pytest.mark.parametrize(
    ("left_delta", "right_delta", "expected_left", "expected_right"),
    [
        (0, 0, 0, 0),
        (1, 0, numpy.sqrt(40 * 175 * 3), 0),
        (0, 1, 0, numpy.sqrt(40 * 175 * 3)),
        (1, 1, numpy.sqrt(40 * 175 * 3), numpy.sqrt(40 * 175 * 3)),
    ],
    ids=("quiet", "left", "right", "bilateral"),
)
def test_lane_activity_uses_signed_pixel_deltas(
    monkeypatch: pytest.MonkeyPatch,
    left_delta: int,
    right_delta: int,
    expected_left: float,
    expected_right: float,
) -> None:
    left_activity, right_activity = _lane_metric(
        monkeypatch,
        left_delta=left_delta,
        right_delta=right_delta,
    )

    assert left_activity == pytest.approx(expected_left)
    assert right_activity == pytest.approx(expected_right)


def test_lane_activity_straddles_policy_pressure_threshold_with_real_metric(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    below_activity, _ = _lane_metric(monkeypatch, left_delta=41)
    above_activity, _ = _lane_metric(monkeypatch, left_delta=42)

    assert below_activity < PRESSURE_ACTIVITY_THRESHOLD
    assert above_activity >= PRESSURE_ACTIVITY_THRESHOLD


class _Emulator:
    def __init__(self) -> None:
        self.clicks: list[tuple[int, int]] = []

    def click(self, x: int, y: int) -> None:
        self.clicks.append((x, y))


class _Logger:
    def __init__(self) -> None:
        self.statuses: list[str] = []
        self.cards_played = 0

    def change_status(self, status: str) -> None:
        self.statuses.append(status)

    def add_card_played(self) -> None:
        self.cards_played += 1


def test_tactical_hold_does_not_click_or_count_a_card(monkeypatch) -> None:
    observation = _observation(
        _card(1, "hog", "push"),
        left_activity=8_000,
        right_activity=500,
    )
    monkeypatch.setattr(fight, "capture_battle_observation", lambda emulator, elapsed_s: observation)
    emulator = _Emulator()
    logger = _Logger()

    decision = fight.play_tactical_action(emulator, logger, False, 45, PolicyState())

    assert decision is not None
    assert decision.action.intent == "hold"
    assert emulator.clicks == []
    assert logger.cards_played == 0
    assert any("no defensive card" in status for status in logger.statuses)


def test_tactical_defense_clicks_selected_card_and_lane(monkeypatch) -> None:
    defense = CardCandidate(slot=2, card_id="cannon", card_group="defense_building", role="defense")
    observation = _observation(defense, left_activity=500, right_activity=9_000)
    monkeypatch.setattr(fight, "capture_battle_observation", lambda emulator, elapsed_s: observation)
    monkeypatch.setattr(
        fight,
        "calculate_play_coords",
        lambda card_group, lane, elapsed_s: (300, 340),
    )
    monkeypatch.setattr(fight.random, "randint", lambda start, end: 0)
    emulator = _Emulator()
    logger = _Logger()

    decision = fight.play_tactical_action(emulator, logger, False, 45, PolicyState())

    assert decision is not None
    assert decision.action.intent == "defend"
    assert decision.action.lane == "right"
    assert emulator.clicks == [fight.HAND_CARDS_COORDS[2], (300, 340)]
    assert logger.cards_played == 1


def test_tactical_spell_uses_confirmed_enemy_position_instead_of_static_tower_coordinate(monkeypatch) -> None:
    spell = CardCandidate(slot=1, card_id="zap", card_group="reactive_spell", role="defense")
    observation = _observation(
        spell,
        left_activity=9_000,
        threat_kind="ground",
        detected_threat_lane="left",
        threat_target_position=(102, 309),
    )
    monkeypatch.setattr(fight, "capture_battle_observation", lambda emulator, elapsed_s: observation)
    emulator = _Emulator()
    logger = _Logger()

    decision = fight.play_tactical_action(emulator, logger, False, 45, PolicyState())

    assert decision is not None
    assert emulator.clicks == [fight.HAND_CARDS_COORDS[1], (102, 309)]


def test_tactical_king_pressure_uses_opened_lane_placement_group(monkeypatch) -> None:
    hog = CardCandidate(
        slot=1,
        card_id="hog",
        card_group="bridge_rush",
        role="push",
        elixir_cost=get_card_elixir_cost("hog"),
    )
    observation = _observation(
        hog,
        elapsed_s=120,
        current_elixir=8,
        destroyed_enemy_lane="left",
    )
    groups: list[str] = []
    monkeypatch.setattr(fight, "capture_battle_observation", lambda emulator, elapsed_s: observation)
    monkeypatch.setattr(
        fight,
        "calculate_play_coords",
        lambda card_group, lane, elapsed_s: groups.append(card_group) or (104, 252),
    )
    emulator = _Emulator()
    logger = _Logger()

    decision = fight.play_tactical_action(emulator, logger, False, 120, PolicyState())

    assert decision is not None
    assert groups == ["opened_lane_pressure"]
    assert emulator.clicks == [fight.HAND_CARDS_COORDS[1], (104, 252)]


def test_tactical_troop_defense_uses_forward_defensive_lane(monkeypatch) -> None:
    wizard = CardCandidate(1, "wizard", "back_support", "support", get_card_elixir_cost("wizard"))
    observation = _observation(wizard, detected_threat_lane="right", threat_kind="ground")
    groups: list[str] = []
    monkeypatch.setattr(fight, "capture_battle_observation", lambda emulator, elapsed_s: observation)
    monkeypatch.setattr(
        fight,
        "calculate_play_coords",
        lambda card_group, lane, elapsed_s: groups.append(card_group) or (282, 345),
    )

    fight.play_tactical_action(_Emulator(), _Logger(), False, 45, PolicyState())

    assert groups == ["defensive_lane"]


def test_tactical_friendly_push_support_uses_forward_support_lane(monkeypatch) -> None:
    healer = CardCandidate(1, "battle_healer", "back_support", "support", get_card_elixir_cost("battle_healer"))
    observation = _observation(
        healer,
        current_elixir=6,
        friendly_push_lane="left",
        friendly_push_strength=1,
    )
    groups: list[str] = []
    monkeypatch.setattr(fight, "capture_battle_observation", lambda emulator, elapsed_s: observation)
    monkeypatch.setattr(
        fight,
        "calculate_play_coords",
        lambda card_group, lane, elapsed_s: groups.append(card_group) or (130, 350),
    )

    fight.play_tactical_action(_Emulator(), _Logger(), False, 45, PolicyState())

    assert groups == ["push_support"]


def test_tactical_giant_push_uses_back_tank_placement_group(monkeypatch) -> None:
    giant = CardCandidate(1, "giant", "tank_back", "push", get_card_elixir_cost("giant"))
    observation = _observation(giant, current_elixir=8, elapsed_s=45)
    groups: list[str] = []
    monkeypatch.setattr(fight, "capture_battle_observation", lambda emulator, elapsed_s: observation)
    monkeypatch.setattr(
        fight,
        "calculate_play_coords",
        lambda card_group, lane, elapsed_s: groups.append(card_group) or (158, 444),
    )

    fight.play_tactical_action(_Emulator(), _Logger(), False, 45, PolicyState())

    assert groups == ["tank_back"]


def test_giant_card_group_uses_deterministic_back_tank_coordinates() -> None:
    assert cd.get_card_group("giant") == "tank_back"
    assert cd.get_card_group("hero_giant") == "tank_back"
    assert cd.calculate_play_coords("tank_back", "left") == (158, 444)
    assert cd.calculate_play_coords("tank_back", "right") == (264, 440)
