from typing import cast

import pytest

from pyclashbot import __main__ as app
from pyclashbot.bot import fight, states
from pyclashbot.bot.battle_policy import BattleAction, PolicyDecision, PolicyState
from pyclashbot.interface import config, ui
from pyclashbot.interface.enums import UIField
from pyclashbot.utils.logger import Logger


class FakeEmulator:
    def __init__(self, *, fail_on_click: int | None = None) -> None:
        self.clicks: list[tuple[int, int]] = []
        self.fail_on_click = fail_on_click

    def click(self, x: int, y: int) -> None:
        if self.fail_on_click == len(self.clicks) + 1:
            raise RuntimeError("tap failed")
        self.clicks.append((x, y))


class FakeLogger:
    def __init__(self) -> None:
        self.cards_played = 0

    def log(self, _message: str) -> None:
        pass

    def set_current_state(self, _state: str, *, console: bool) -> None:
        pass

    def change_status(self, status: str) -> None:
        pass

    def get_cards_played(self) -> int:
        return self.cards_played


def test_tactical_loop_decides_before_any_elixir_wait_and_reobserves_after_hold(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    in_battle = iter((True, False))
    calls: list[str] = []
    sleeps: list[float] = []
    hold = PolicyDecision(
        BattleAction("hold", None, None, "reserve"),
        PolicyState(),
    )
    monkeypatch.setattr(fight, "create_default_bridge_iar", lambda _emulator: None)
    monkeypatch.setattr(fight, "_maybe_start_fight_recording", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(fight, "check_for_in_battle_with_delay", lambda _emulator: next(in_battle))
    monkeypatch.setattr(fight, "check_if_battle_has_ended", lambda _emulator: True)
    monkeypatch.setattr(
        fight,
        "play_tactical_action",
        lambda *_args, **_kwargs: calls.append("decision") or hold,
    )
    monkeypatch.setattr(
        fight,
        "wait_for_elixir",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("tactical loop waited before deciding")),
    )
    monkeypatch.setattr(fight, "stop_fight_capture", lambda: None)
    monkeypatch.setattr(fight.time, "sleep", sleeps.append)

    assert fight._fight_loop(object(), _logger(), False, "Trophy Road") is True
    assert calls == ["decision"]
    assert fight.TACTICAL_POLL_INTERVAL_S in sleeps


def _logger() -> Logger:
    return cast("Logger", FakeLogger())


def _emote_field() -> UIField:
    return getattr(UIField, "ALLOW_BATTLE_EMOTES_TOGGLE")


def test_emote_toggle_is_an_off_by_default_persisted_option() -> None:
    field = _emote_field()
    job = next(job for job in config.JOBS if job.key == field)
    options = next(fields for column in ui._JOB_TAB_COLUMNS for title, fields in column if title == "Options")

    assert field.value == "allow_battle_emotes_toggle"
    assert job.title == "Allow battle emotes"
    assert job.default is False
    assert field.value in config.USER_CONFIG_KEYS
    assert field in options


def test_missing_emote_setting_resolves_false_in_worker_job() -> None:
    field = _emote_field()

    assert app.make_job_dictionary({})[field.value] is False


def test_explicit_emote_opt_in_reaches_worker_job() -> None:
    field = _emote_field()

    assert app.make_job_dictionary({field.value: True})[field.value] is True


@pytest.mark.parametrize("fight_mode", ["Classic 1v1", "Trophy Road"])
def test_both_1v1_modes_use_threat_aware_tactical_policy(fight_mode: str) -> None:
    assert fight.uses_tactical_policy(fight_mode) is True


def test_2v2_keeps_existing_non_tactical_loop() -> None:
    assert fight.uses_tactical_policy("Classic 2v2") is False


@pytest.mark.parametrize(("setting", "expected"), [(None, False), (True, True)])
def test_fight_state_passes_emote_setting_to_battle_loop(
    monkeypatch: pytest.MonkeyPatch,
    setting: bool | None,
    expected: bool,
) -> None:
    captured: dict[str, object] = {}

    def fake_do_fight_state(*_args: object, **kwargs: object) -> bool:
        captured.update(kwargs)
        return True

    monkeypatch.setattr(states, "mode_used_in_1v1", "Classic 1v1")
    monkeypatch.setattr(states, "do_fight_state", fake_do_fight_state)
    monkeypatch.setattr(states.time, "sleep", lambda _seconds: None)
    job_list: dict[object, object] = {
        UIField.RANDOM_PLAYS_USER_TOGGLE: False,
        UIField.RECORD_FIGHTS_TOGGLE: False,
    }
    if setting is not None:
        job_list[_emote_field()] = setting

    next_state = states.state_tree(
        object(),
        _logger(),
        "1v1_fight",
        job_list,
        states.StateHistory(_logger()),
        states.StateOrder(),
    )

    assert captured["allow_emotes"] is expected
    assert next_state == "2v2_fight"


def test_default_policy_sends_no_automatic_emote(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(fight.random, "randint", lambda _start, _end: 1)
    emulator = FakeEmulator()

    sent = fight.BattleEmotePolicy().maybe_send(emulator, _logger())

    assert sent is False
    assert emulator.clicks == []


def test_opted_in_policy_caps_successful_emotes_and_resets_per_battle(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(fight.random, "randint", lambda _start, _end: 1)
    monkeypatch.setattr(fight.random, "choice", lambda choices: choices[0])
    monkeypatch.setattr(fight.time, "sleep", lambda _seconds: None)
    emulator = FakeEmulator()
    logger = _logger()

    first_battle = fight.BattleEmotePolicy(allow_emotes=True)
    assert first_battle.maybe_send(emulator, logger) is True
    assert first_battle.maybe_send(emulator, logger) is False

    second_battle = fight.BattleEmotePolicy(allow_emotes=True)
    assert second_battle.maybe_send(emulator, logger) is True

    assert emulator.clicks == [
        fight.EMOTE_BUTTON_COORD,
        fight.EMOTE_ICON_COORDS[0],
        fight.EMOTE_BUTTON_COORD,
        fight.EMOTE_ICON_COORDS[0],
    ]


def test_failed_emote_is_not_recorded_as_battle_success(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(fight.random, "randint", lambda _start, _end: 1)
    monkeypatch.setattr(fight.random, "choice", lambda choices: choices[0])
    monkeypatch.setattr(fight.time, "sleep", lambda _seconds: None)
    emulator = FakeEmulator(fail_on_click=2)
    policy = fight.BattleEmotePolicy(allow_emotes=True)

    with pytest.raises(RuntimeError, match="tap failed"):
        policy.maybe_send(emulator, _logger())

    assert policy.sent is False


def test_random_fight_state_passes_emote_opt_in_to_random_loop(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}

    def fake_random_loop(*_args: object, **kwargs: object) -> bool:
        captured.update(kwargs)
        return True

    monkeypatch.setattr(fight, "wait_for_battle_start", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(fight, "_random_fight_loop", fake_random_loop)
    monkeypatch.setattr(fight.time, "sleep", lambda _seconds: None)

    assert (
        fight.do_fight_state(
            object(),
            Logger(stats=None, timed=False),
            True,
            "Classic 1v1",
            allow_emotes=True,
        )
        is True
    )
    assert captured["allow_emotes"] is True


def test_random_fight_loop_caps_opted_in_emotes_at_one_per_battle(monkeypatch: pytest.MonkeyPatch) -> None:
    in_battle = iter((True, True, False))
    monkeypatch.setattr(fight, "_maybe_start_fight_recording", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(fight, "create_default_bridge_iar", lambda _emulator: None)
    monkeypatch.setattr(fight, "check_for_in_battle_with_delay", lambda _emulator: next(in_battle))
    monkeypatch.setattr(fight, "check_if_battle_has_ended", lambda _emulator: True)
    monkeypatch.setattr(fight, "wait_for_elixir", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(fight, "play_random_available_card", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(fight, "stop_fight_capture", lambda: None)
    monkeypatch.setattr(fight.random, "randint", lambda start, _end: 1 if start == 0 else start)
    monkeypatch.setattr(fight.random, "choice", lambda choices: choices[0])
    monkeypatch.setattr(fight.time, "time", lambda: 0.0)
    monkeypatch.setattr(fight.time, "sleep", lambda _seconds: None)
    emulator = FakeEmulator()

    assert fight._random_fight_loop(emulator, _logger(), allow_emotes=True) is True
    assert emulator.clicks == [fight.EMOTE_BUTTON_COORD, fight.EMOTE_ICON_COORDS[0]]
