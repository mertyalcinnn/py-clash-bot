"""Pure, deterministic tactical policy for Classic 1v1 battles."""

from dataclasses import dataclass
from typing import Literal

from pyclashbot.bot.card_capabilities import get_card_capabilities
from pyclashbot.bot.card_costs import get_card_elixir_cost
from pyclashbot.bot.card_matchups import get_enemy_card_profile, get_exact_counter_rank

CardRole = Literal["defense", "support", "push"]
Lane = Literal["left", "right"]
Intent = Literal["defend", "support", "hold", "push", "counter_push"]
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

PRESSURE_ACTIVITY_THRESHOLD = 6_000
LANE_DOMINANCE_MARGIN = 1_000
RECENT_SLOT_LIMIT = 3
EMERGENCY_DEFENSE_RESERVE = 0
FRIENDLY_PUSH_SUPPORT_RESERVE = 2
QUIET_OFFENSE_RESERVE = 3
KING_PRESSURE_ELIXIR = 8
PRIMARY_WIN_CONDITION_MIN_ELIXIR = 8
PRIMARY_WIN_CONDITIONS = frozenset({"giant", "hero_giant"})
QUIET_OFFENSE_EXCLUDED_CARDS = frozenset(
    {
        "battle_healer",
        "hero_knight",
        "hero_mini_pekka",
        "knight",
        "mini_pekka",
    },
)
POCKET_PRESSURE_GROUPS = frozenset({"bridge_rush"})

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
_SPELL_GROUPS = frozenset({"center_spell", "lane_spell", "large_spell", "reactive_spell", "tornado", "rocket"})


@dataclass(frozen=True)
class CardCandidate:
    """A recognized card in an available hand slot."""

    slot: int
    card_id: str
    card_group: str
    role: CardRole
    elixir_cost: int | None = None


@dataclass(frozen=True)
class BattleObservation:
    """Inputs visible to the policy for one decision."""

    elapsed_s: float
    left_activity: float
    right_activity: float
    candidates: tuple[CardCandidate, ...]
    threat_kind: ThreatKind = "ground"
    threat_archetype: ThreatArchetype = "unknown"
    enemy_card_id: str | None = None
    detected_threat_lane: Lane | None = None
    current_elixir: int = 10
    friendly_push_lane: Lane | None = None
    friendly_push_strength: int = 0
    threat_target_position: tuple[int, int] | None = None
    destroyed_enemy_lane: Lane | None = None


@dataclass(frozen=True)
class PolicyState:
    """Small per-battle history used for counter-pushes and tie-breaking."""

    previous_threatened_lane: Lane | None = None
    recent_slots: tuple[int, ...] = ()
    last_lane: Lane | None = None
    pending_support_lane: Lane | None = None


@dataclass(frozen=True)
class BattleAction:
    """A legal card play or an explicit decision to hold."""

    intent: Intent
    card: CardCandidate | None
    lane: Lane | None
    reason: str
    target_position: tuple[int, int] | None = None
    advanced_placement: bool = False
    forward_placement: bool = False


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
    enemy_profile = get_enemy_card_profile(observation.enemy_card_id)
    threat_kind = enemy_profile.kind if enemy_profile.kind != "unknown" else observation.threat_kind
    threat_archetype = enemy_profile.archetype if enemy_profile.archetype != "unknown" else observation.threat_archetype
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
        card = _choose_defensive_candidate(
            observation.candidates,
            threat_kind,
            threat_archetype,
            state,
            observation.current_elixir,
            observation.threat_target_position,
            observation.enemy_card_id,
        )
        if card is None:
            return _decision(
                BattleAction(
                    intent="hold",
                    card=None,
                    lane=threatened_lane,
                    reason=(
                        f"{threatened_lane.title()}-lane {threat_kind}/{threat_archetype} "
                        "activity is elevated "
                        "but no defensive card compatible with the threat is available — holding"
                    ),
                ),
                state,
                previous_threatened_lane=None,
            )
        exact_counter = get_exact_counter_rank(observation.enemy_card_id, card.card_id) is not None
        counter_label = "exact counter " if exact_counter else ""
        return _decision(
            BattleAction(
                intent="defend",
                card=card,
                lane=threatened_lane,
                reason=(
                    f"Defending elevated {threat_kind}/{threat_archetype} activity on the "
                    f"{threatened_lane} lane with {counter_label}{card.card_id}"
                ),
                target_position=(observation.threat_target_position if card.card_group in _SPELL_GROUPS else None),
            ),
            state,
            previous_threatened_lane=threatened_lane,
        )

    if state.pending_support_lane is not None:
        card = _choose_candidate(
            observation.candidates,
            ("support",),
            state,
            current_elixir=observation.current_elixir,
            reserve=FRIENDLY_PUSH_SUPPORT_RESERVE,
        )
        if card is None:
            return _decision(
                BattleAction(
                    intent="hold",
                    card=None,
                    lane=state.pending_support_lane,
                    reason=(
                        "Giant push is active but no verified support card preserves "
                        f"the {FRIENDLY_PUSH_SUPPORT_RESERVE} elixir reserve — holding"
                    ),
                ),
                state,
                previous_threatened_lane=None,
                pending_support_lane=state.pending_support_lane,
            )
        return _decision(
            BattleAction(
                intent="support",
                card=card,
                lane=state.pending_support_lane,
                reason=f"Supporting the Giant push with {card.card_id} on the same lane",
                forward_placement=True,
            ),
            state,
            previous_threatened_lane=None,
        )

    if observation.friendly_push_lane is not None and observation.friendly_push_strength > 0:
        card = _choose_candidate(
            observation.candidates,
            ("support",),
            state,
            current_elixir=observation.current_elixir,
            reserve=FRIENDLY_PUSH_SUPPORT_RESERVE,
        )
        if card is None:
            return _decision(
                BattleAction(
                    intent="hold",
                    card=None,
                    lane=observation.friendly_push_lane,
                    reason=(
                        "Friendly push is active but no verified support card preserves "
                        f"the {FRIENDLY_PUSH_SUPPORT_RESERVE} elixir reserve — holding"
                    ),
                ),
                state,
                previous_threatened_lane=None,
            )
        return _decision(
            BattleAction(
                intent="support",
                card=card,
                lane=observation.friendly_push_lane,
                reason=(
                    f"Supporting the friendly {observation.friendly_push_lane}-lane push "
                    f"with {card.card_id} while preserving {FRIENDLY_PUSH_SUPPORT_RESERVE} elixir"
                ),
                forward_placement=True,
            ),
            state,
            previous_threatened_lane=None,
        )

    if state.previous_threatened_lane is not None:
        card = _choose_candidate(
            observation.candidates,
            ("push", "support"),
            state,
            current_elixir=observation.current_elixir,
            reserve=FRIENDLY_PUSH_SUPPORT_RESERVE,
        )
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

    primary_win_condition = _choose_primary_win_condition(
        observation.candidates,
        state,
        current_elixir=observation.current_elixir,
    )
    if primary_win_condition is not None:
        lane = _next_quiet_lane(state)
        if observation.destroyed_enemy_lane is not None:
            lane = "right" if observation.destroyed_enemy_lane == "left" else "left"
        return _decision(
            BattleAction(
                intent="push",
                card=primary_win_condition,
                lane=lane,
                reason=f"Lane activity is quiet — starting a Giant push from the back on the {lane} lane",
            ),
            state,
            previous_threatened_lane=None,
            pending_support_lane=lane,
        )

    preferred_roles: tuple[CardRole, ...]
    if observation.elapsed_s < 90:
        preferred_roles = ("support", "push")
    else:
        preferred_roles = ("push", "support")

    card = _choose_candidate(
        observation.candidates,
        preferred_roles,
        state,
        current_elixir=observation.current_elixir,
        reserve=QUIET_OFFENSE_RESERVE,
        excluded_card_ids=QUIET_OFFENSE_EXCLUDED_CARDS,
    )
    if card is None:
        return _decision(
            BattleAction(
                intent="hold",
                card=None,
                lane=None,
                reason=(
                    "No verified support or push card preserves the "
                    f"{QUIET_OFFENSE_RESERVE} elixir reserve in the quiet state — holding"
                ),
            ),
            state,
            previous_threatened_lane=None,
        )

    lane = _next_quiet_lane(state)
    advanced_placement = False
    if observation.destroyed_enemy_lane is not None:
        if observation.current_elixir >= KING_PRESSURE_ELIXIR and card.card_group in POCKET_PRESSURE_GROUPS:
            lane = observation.destroyed_enemy_lane
            advanced_placement = True
        else:
            lane = "right" if observation.destroyed_enemy_lane == "left" else "left"
    chosen_intent: Intent = "support" if card.role == "support" else "push"
    return _decision(
        BattleAction(
            intent=chosen_intent,
            card=card,
            lane=lane,
            reason=f"Lane activity is quiet — {chosen_intent.replace('_', ' ')} with {card.card_id}",
            advanced_placement=advanced_placement,
        ),
        state,
        previous_threatened_lane=None,
    )


def _threatened_lane(observation: BattleObservation) -> Lane | Literal["ambiguous"] | None:
    if observation.detected_threat_lane is not None:
        return observation.detected_threat_lane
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
    *,
    current_elixir: int,
    reserve: int,
    excluded_card_ids: frozenset[str] = frozenset(),
) -> CardCandidate | None:
    for role in roles:
        matching = [
            card
            for card in candidates
            if card.role == role
            and card.card_id not in excluded_card_ids
            and _can_spend(card, current_elixir=current_elixir, reserve=reserve)
        ]
        if matching:
            return min(matching, key=lambda card: (card.slot in state.recent_slots, card.slot))
    return None


def _choose_primary_win_condition(
    candidates: tuple[CardCandidate, ...],
    state: PolicyState,
    *,
    current_elixir: int,
) -> CardCandidate | None:
    if current_elixir < PRIMARY_WIN_CONDITION_MIN_ELIXIR:
        return None
    matching = [
        card
        for card in candidates
        if card.card_id in PRIMARY_WIN_CONDITIONS
        and _can_spend(card, current_elixir=current_elixir, reserve=QUIET_OFFENSE_RESERVE)
    ]
    if not matching:
        return None
    return min(matching, key=lambda card: (card.slot in state.recent_slots, card.slot))


def _choose_defensive_candidate(
    candidates: tuple[CardCandidate, ...],
    threat_kind: ThreatKind,
    threat_archetype: ThreatArchetype,
    state: PolicyState,
    current_elixir: int,
    threat_target_position: tuple[int, int] | None,
    enemy_card_id: str | None,
) -> CardCandidate | None:
    compatible: list[CardCandidate] = []
    for card in candidates:
        capabilities = get_card_capabilities(card.card_id)
        if not _can_spend(card, current_elixir=current_elixir, reserve=EMERGENCY_DEFENSE_RESERVE):
            continue
        if card.card_group in _SPELL_GROUPS and threat_target_position is None:
            continue
        if not capabilities.defensive:
            continue
        if threat_kind == "air" and not capabilities.targets_air:
            continue
        if threat_kind == "ground" and not capabilities.targets_ground:
            continue
        if threat_kind == "mixed" and not (capabilities.targets_air and capabilities.targets_ground):
            continue
        if threat_kind == "unknown" and not (capabilities.targets_air and capabilities.targets_ground):
            continue
        compatible.append(card)

    if not compatible:
        return None
    # Retain the existing preference for placement-classified defensive cards,
    # then the deterministic recent-slot/slot tie break.
    return min(
        compatible,
        key=lambda card: (
            _exact_counter_sort_key(enemy_card_id, card),
            -_counter_score(card, threat_archetype),
            card.role != "defense",
            card.slot in state.recent_slots,
            card.slot,
        ),
    )


def _exact_counter_sort_key(enemy_card_id: str | None, card: CardCandidate) -> tuple[int, int]:
    rank = get_exact_counter_rank(enemy_card_id, card.card_id)
    return (1, 0) if rank is None else (0, rank)


def _counter_score(card: CardCandidate, threat_archetype: ThreatArchetype) -> int:
    """Score explicit tactical counters without guessing an unknown threat."""
    capabilities = get_card_capabilities(card.card_id)
    if threat_archetype in ("air_swarm", "ground_swarm"):
        return 3 if capabilities.splash else 0
    if threat_archetype in ("air_tank", "ground_tank"):
        return 3 if capabilities.anti_tank else 0
    if threat_archetype == "building_rusher":
        return 3 if capabilities.kite else 1 if capabilities.anti_tank else 0
    if threat_archetype == "inferno":
        return 3 if capabilities.reset else 0
    if threat_archetype == "ranged_support":
        return 2 if capabilities.splash else 0
    return 0


def _can_spend(card: CardCandidate, *, current_elixir: int, reserve: int) -> bool:
    cost = card.elixir_cost
    if cost is None:
        cost = get_card_elixir_cost(card.card_id, current_elixir=current_elixir)
    return cost is not None and cost + reserve <= current_elixir


def _next_quiet_lane(state: PolicyState) -> Lane:
    return "right" if state.last_lane == "left" else "left"


def _decision(
    action: BattleAction,
    state: PolicyState,
    *,
    previous_threatened_lane: Lane | None,
    pending_support_lane: Lane | None = None,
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
            pending_support_lane=pending_support_lane,
        ),
    )
