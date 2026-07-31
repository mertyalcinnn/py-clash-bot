"""Pure, deterministic tactical policy for Classic 1v1 battles."""

from dataclasses import dataclass
from typing import Literal

CardRole = Literal["defense", "support", "push"]
Lane = Literal["left", "right"]
Intent = Literal["defend", "support", "hold", "push", "counter_push"]

PRESSURE_ACTIVITY_THRESHOLD = 6_000
LANE_DOMINANCE_MARGIN = 1_000
RECENT_SLOT_LIMIT = 3

_DEFENSE_GROUPS = frozenset(
    {
        "center_spell",
        "defense_building",
        "lane_spell",
        "large_spell",
        "reactive_spell",
        "spirit",
        "tornado",
    },
)
_SUPPORT_GROUPS = frozenset({"back_support", "king_lane", "princess"})


@dataclass(frozen=True)
class CardCandidate:
    """A recognized card in an available hand slot."""

    slot: int
    card_id: str
    card_group: str
    role: CardRole


@dataclass(frozen=True)
class BattleObservation:
    """Inputs visible to the policy for one decision."""

    elapsed_s: float
    left_activity: float
    right_activity: float
    candidates: tuple[CardCandidate, ...]


@dataclass(frozen=True)
class PolicyState:
    """Small per-battle history used for counter-pushes and tie-breaking."""

    previous_threatened_lane: Lane | None = None
    recent_slots: tuple[int, ...] = ()
    last_lane: Lane | None = None


@dataclass(frozen=True)
class BattleAction:
    """A legal card play or an explicit decision to hold."""

    intent: Intent
    card: CardCandidate | None
    lane: Lane | None
    reason: str


@dataclass(frozen=True)
class PolicyDecision:
    action: BattleAction
    next_state: PolicyState


def classify_card_role(card_group: str) -> CardRole:
    """Map placement groups to broad tactical roles."""
    if card_group in _DEFENSE_GROUPS:
        return "defense"
    if card_group in _SUPPORT_GROUPS or card_group == "No group":
        return "support"
    return "push"


def choose_action(observation: BattleObservation, state: PolicyState) -> PolicyDecision:
    """Choose an explainable action from the currently available candidates."""
    threatened_lane = _threatened_lane(observation)

    if threatened_lane == "ambiguous":
        return _decision(
            BattleAction(
                intent="hold",
                card=None,
                lane=None,
                reason="Activity is high in both lanes without a clear threatened lane — holding",
            ),
            state,
            previous_threatened_lane=None,
        )

    if threatened_lane is not None:
        card = _choose_candidate(observation.candidates, ("defense",), state)
        if card is None:
            return _decision(
                BattleAction(
                    intent="hold",
                    card=None,
                    lane=threatened_lane,
                    reason=f"{threatened_lane.title()}-lane activity is elevated but no defensive card is available — holding",
                ),
                state,
                previous_threatened_lane=threatened_lane,
            )
        return _decision(
            BattleAction(
                intent="defend",
                card=card,
                lane=threatened_lane,
                reason=f"Defending elevated {threatened_lane}-lane activity with {card.card_id}",
            ),
            state,
            previous_threatened_lane=threatened_lane,
        )

    if state.previous_threatened_lane is not None:
        card = _choose_candidate(observation.candidates, ("push", "support"), state)
        if card is not None:
            return _decision(
                BattleAction(
                    intent="counter_push",
                    card=card,
                    lane=state.previous_threatened_lane,
                    reason=(
                        f"Activity cleared on the {state.previous_threatened_lane} lane — counter-pushing with {card.card_id}"
                    ),
                ),
                state,
                previous_threatened_lane=None,
            )

    preferred_roles: tuple[CardRole, ...]
    if observation.elapsed_s < 90:
        preferred_roles = ("support", "push")
    else:
        preferred_roles = ("push", "support")

    card = _choose_candidate(observation.candidates, preferred_roles, state)
    if card is None:
        return _decision(
            BattleAction(
                intent="hold",
                card=None,
                lane=None,
                reason="No support or push card is available in the quiet state — holding",
            ),
            state,
            previous_threatened_lane=None,
        )

    lane = _next_quiet_lane(state)
    chosen_intent: Intent = "support" if card.role == "support" else "push"
    return _decision(
        BattleAction(
            intent=chosen_intent,
            card=card,
            lane=lane,
            reason=f"Lane activity is quiet — {chosen_intent.replace('_', ' ')} with {card.card_id}",
        ),
        state,
        previous_threatened_lane=None,
    )


def _threatened_lane(observation: BattleObservation) -> Lane | Literal["ambiguous"] | None:
    highest_activity = max(observation.left_activity, observation.right_activity)
    if highest_activity < PRESSURE_ACTIVITY_THRESHOLD:
        return None
    if abs(observation.left_activity - observation.right_activity) < LANE_DOMINANCE_MARGIN:
        return "ambiguous"
    return "left" if observation.left_activity > observation.right_activity else "right"


def _choose_candidate(
    candidates: tuple[CardCandidate, ...],
    roles: tuple[CardRole, ...],
    state: PolicyState,
) -> CardCandidate | None:
    for role in roles:
        matching = [card for card in candidates if card.role == role]
        if matching:
            return min(matching, key=lambda card: (card.slot in state.recent_slots, card.slot))
    return None


def _next_quiet_lane(state: PolicyState) -> Lane:
    return "right" if state.last_lane == "left" else "left"


def _decision(
    action: BattleAction,
    state: PolicyState,
    *,
    previous_threatened_lane: Lane | None,
) -> PolicyDecision:
    recent_slots = state.recent_slots
    if action.card is not None:
        recent_slots = (*recent_slots, action.card.slot)[-RECENT_SLOT_LIMIT:]
    return PolicyDecision(
        action=action,
        next_state=PolicyState(
            previous_threatened_lane=previous_threatened_lane,
            recent_slots=recent_slots,
            last_lane=action.lane or state.last_lane,
        ),
    )
