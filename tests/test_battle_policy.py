from pyclashbot.bot import card_detection as cd
from pyclashbot.bot import fight
from pyclashbot.bot.battle_policy import (
    BattleObservation,
    CardCandidate,
    CardRole,
    PolicyState,
    choose_action,
)


def _card(slot: int, card_id: str, role: CardRole) -> CardCandidate:
    return CardCandidate(slot=slot, card_id=card_id, card_group=role, role=role)


def _observation(
    *cards: CardCandidate,
    elapsed_s: float = 45,
    left_activity: float = 0,
    right_activity: float = 0,
) -> BattleObservation:
    return BattleObservation(
        elapsed_s=elapsed_s,
        left_activity=left_activity,
        right_activity=right_activity,
        candidates=cards,
    )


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
        _card(3, "musketeer", "support"),
        left_activity=8_000,
        right_activity=500,
    )

    decision = choose_action(observation, PolicyState())

    assert decision.action.intent == "hold"
    assert decision.action.card is None
    assert decision.action.lane == "left"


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
    monkeypatch.setattr(cd, "check_which_cards_are_available", lambda emulator: [1, 3])
    monkeypatch.setattr(cd, "identify_hand_cards", lambda emulator, slot: card_ids[slot])
    monkeypatch.setattr(cd, "get_lane_activity", lambda: (8_500.0, 900.0))

    observation = cd.capture_battle_observation(object(), elapsed_s=32)

    assert observation.left_activity == 8_500
    assert observation.right_activity == 900
    assert [(card.slot, card.card_id, card.role) for card in observation.candidates] == [
        (1, "cannon", "defense"),
        (3, "hog", "push"),
    ]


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
