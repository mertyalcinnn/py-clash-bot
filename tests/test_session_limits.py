"""Offline tests for the worker's fixed session safety limits."""

from typing import TYPE_CHECKING, cast

import pytest

from pyclashbot import __main__ as app
from pyclashbot.bot import fight, war
from pyclashbot.bot import worker as worker_module
from pyclashbot.bot.session_limits import (
    BATTLE_LIMIT_REASON,
    SESSION_BATTLE_LIMIT,
    SESSION_DURATION_LIMIT_SECONDS,
    TIME_LIMIT_REASON,
    get_session_limit_reason,
)
from pyclashbot.utils.logger import Logger, ProcessLogger

if TYPE_CHECKING:
    from pyclashbot.bot.worker import WorkerProcess
    from pyclashbot.interface.ui import PyClashBotUI


class _RecordingLogger(ProcessLogger):
    def __init__(self) -> None:
        super().__init__(stats_queue=None, timed=False)
        self.statuses: list[str] = []

    def change_status(self, status: str) -> None:
        self.statuses.append(status)
        super().change_status(status)


class _ShutdownEvent:
    def __init__(self, is_set: bool = False) -> None:
        self._is_set = is_set

    def is_set(self) -> bool:
        return self._is_set


class _ClickingEmulator:
    def click(self, _x: int, _y: int) -> None:
        pass


class _ParentProcess:
    def __init__(self, *, alive: bool = True) -> None:
        self.alive = alive
        self.joined = False
        self.terminated = False

    def is_alive(self) -> bool:
        return self.alive

    def terminate(self) -> None:
        self.terminated = True
        self.alive = False

    def join(self, timeout: float | None = None) -> None:
        self.joined = True

    def kill(self) -> None:
        self.alive = False


class _ParentShutdownEvent:
    def __init__(self) -> None:
        self.was_set = False

    def set(self) -> None:
        self.was_set = True


class _ParentUI:
    def __init__(self) -> None:
        self.button_state = "running"
        self.after_calls = 0
        self.status = ""

    def set_button_state(self, state: str) -> None:
        self.button_state = state

    def after(self, _delay: int, _callback: object) -> None:
        self.after_calls += 1

    def update_stats(self, _stats: object) -> None:
        pass

    def set_status(self, status: str) -> None:
        self.status = status

    def get_button_state(self) -> str:
        return self.button_state

    def can_start(self) -> bool:
        return True

    def append_log(self, _status: str) -> None:
        pass


class _ParentDiscord:
    def sync(self, _enabled: bool, _stats: object) -> None:
        pass


def _worker(event: _ShutdownEvent) -> worker_module.WorkerProcess:
    worker = worker_module.WorkerProcess.__new__(worker_module.WorkerProcess)
    worker.shutdown_event = event
    return worker


def test_session_limit_reason_is_none_below_both_boundaries() -> None:
    assert (
        get_session_limit_reason(
            elapsed_seconds=SESSION_DURATION_LIMIT_SECONDS - 0.001,
            completed_battles=SESSION_BATTLE_LIMIT - 1,
        )
        is None
    )


@pytest.mark.parametrize(
    ("elapsed_seconds", "completed_battles", "expected"),
    [
        (SESSION_DURATION_LIMIT_SECONDS, 0, TIME_LIMIT_REASON),
        (0, SESSION_BATTLE_LIMIT, BATTLE_LIMIT_REASON),
        (SESSION_DURATION_LIMIT_SECONDS, SESSION_BATTLE_LIMIT, TIME_LIMIT_REASON),
    ],
)
def test_session_limit_reason_stops_at_exact_boundary_and_time_wins_a_tie(
    elapsed_seconds: float,
    completed_battles: int,
    expected: str,
) -> None:
    assert (
        get_session_limit_reason(
            elapsed_seconds=elapsed_seconds,
            completed_battles=completed_battles,
        )
        == expected
    )


def test_logger_tracks_one_authoritative_completed_battle_counter() -> None:
    logger = Logger(stats=None, timed=False)

    logger.add_completed_battle()

    assert logger.completed_battles == 1
    assert logger.get_stats()["completed_battles"] == 1


@pytest.mark.parametrize("mode", ["Classic 1v1", "Trophy Road", "Classic 2v2"])
def test_successful_standard_battle_increments_completed_counter_once(
    monkeypatch: pytest.MonkeyPatch,
    mode: str,
) -> None:
    logger = Logger(stats=None, timed=False)
    monkeypatch.setattr(fight, "wait_for_battle_start", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(fight, "_fight_loop", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(fight.time, "sleep", lambda _seconds: None)

    assert fight.do_fight_state(object(), logger, False, mode) is True
    assert logger.completed_battles == 1


def test_failed_standard_battle_does_not_increment_completed_counter(monkeypatch: pytest.MonkeyPatch) -> None:
    logger = Logger(stats=None, timed=False)
    monkeypatch.setattr(fight, "wait_for_battle_start", lambda *_args, **_kwargs: False)

    assert fight.do_fight_state(object(), logger, False, "Classic 1v1") is False
    assert logger.completed_battles == 0


@pytest.mark.parametrize("random_mode", [False, True], ids=("normal", "random"))
def test_unconfirmed_detection_losses_do_not_complete_standard_battle(
    monkeypatch: pytest.MonkeyPatch,
    random_mode: bool,
) -> None:
    logger = Logger(stats=None, timed=False)
    monkeypatch.setattr(fight, "wait_for_battle_start", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(fight, "_maybe_start_fight_recording", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(fight, "create_default_bridge_iar", lambda _emulator: None)
    monkeypatch.setattr(fight, "check_for_in_battle_with_delay", lambda _emulator: False)
    monkeypatch.setattr(fight, "check_if_battle_has_ended", lambda _emulator: False)
    monkeypatch.setattr(fight.time, "sleep", lambda _seconds: None)

    assert fight.do_fight_state(object(), logger, random_mode, "Classic 1v1") is False
    assert logger.completed_battles == 0


def test_unconfirmed_detection_losses_during_elixir_wait_do_not_complete_battle(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    logger = Logger(stats=None, timed=False)
    battle_checks = iter((True, False, False, False, False))
    monkeypatch.setattr(fight, "wait_for_battle_start", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(fight, "_maybe_start_fight_recording", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(fight, "create_default_bridge_iar", lambda _emulator: None)
    monkeypatch.setattr(fight, "check_for_in_battle_with_delay", lambda _emulator: next(battle_checks))
    monkeypatch.setattr(fight, "check_if_battle_has_ended", lambda _emulator: False)
    monkeypatch.setattr(fight, "count_elixir", lambda *_args: False)
    monkeypatch.setattr(fight, "check_which_cards_are_available", lambda _emulator: [])
    monkeypatch.setattr(fight, "is_hero_champion_ability_visible", lambda _emulator: False)
    monkeypatch.setattr(fight, "switch_side", lambda: (0, "left"))
    monkeypatch.setattr(fight.time, "sleep", lambda _seconds: None)

    # Elixir-wait recovery remains the non-tactical Classic 2v2 path; both
    # 1v1 modes now re-observe directly instead of entering this wait loop.
    assert fight.do_fight_state(object(), logger, False, "Classic 2v2") is False
    assert logger.completed_battles == 0


def _stub_war_flow(
    monkeypatch: pytest.MonkeyPatch,
    *,
    can_battle: bool,
    return_to_main: bool = True,
) -> None:
    monkeypatch.setattr(war, "check_if_on_clash_main_menu", lambda _emulator: return_to_main)
    monkeypatch.setattr(war, "check_if_on_war", lambda _emulator: True)
    monkeypatch.setattr(war, "navigate_main_page", lambda *_args: True)
    monkeypatch.setattr(war, "_ensure_all_war_decks", lambda *_args: None)
    monkeypatch.setattr(war, "_find_and_click_war_battle_icon", lambda *_args: True)
    monkeypatch.setattr(war, "check_if_can_war_battle", lambda _emulator: can_battle)
    monkeypatch.setattr(war, "wait_for_battle_start", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(war, "war_battle_loop", lambda *_args: True)
    monkeypatch.setattr(war, "_dismiss_war_post_battle", lambda *_args: True)
    monkeypatch.setattr(war.time, "sleep", lambda _seconds: None)


def test_completed_war_battle_increments_counter_after_returning_to_main(monkeypatch: pytest.MonkeyPatch) -> None:
    logger = Logger(stats=None, timed=False)
    _stub_war_flow(monkeypatch, can_battle=True)

    assert war.war_state(_ClickingEmulator(), logger) is True
    assert logger.completed_battles == 1


def test_no_war_available_visit_does_not_increment_counter(monkeypatch: pytest.MonkeyPatch) -> None:
    logger = Logger(stats=None, timed=False)
    _stub_war_flow(monkeypatch, can_battle=False)

    assert war.war_state(_ClickingEmulator(), logger) is True
    assert logger.completed_battles == 0


def test_completed_war_battle_without_main_menu_return_does_not_increment_counter(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    logger = Logger(stats=None, timed=False)
    main_menu_checks = iter((True, False))
    _stub_war_flow(monkeypatch, can_battle=True)
    monkeypatch.setattr(war, "check_if_on_clash_main_menu", lambda _emulator: next(main_menu_checks))

    assert war.war_state(_ClickingEmulator(), logger) is False
    assert logger.completed_battles == 0


def test_unconfirmed_detection_losses_fail_war_battle(monkeypatch: pytest.MonkeyPatch) -> None:
    logger = Logger(stats=None, timed=False)
    monkeypatch.setattr(war, "check_for_in_battle_with_delay", lambda _emulator: False)
    monkeypatch.setattr(war, "check_if_battle_has_ended", lambda _emulator: False)
    monkeypatch.setattr(war.time, "sleep", lambda _seconds: None)

    assert war.war_battle_loop(_ClickingEmulator(), logger) is False
    assert logger.completed_battles == 0


def test_worker_uses_startup_baseline_across_restart_and_exits_at_tenth_battle(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    logger = _RecordingLogger()
    for _ in range(7):
        logger.add_completed_battle()
    calls = 0

    def fake_state_tree(*_args: object) -> str:
        nonlocal calls
        calls += 1
        if calls == 2:
            return "restart"
        logger.add_completed_battle()
        return "start"

    monkeypatch.setattr(worker_module, "state_tree", fake_state_tree)
    monkeypatch.setattr(worker_module.time, "monotonic", lambda: 0.0)

    result = _worker(_ShutdownEvent())._run_bot_loop(object(), {}, logger)

    assert result == BATTLE_LIMIT_REASON
    assert calls == 11
    assert logger.completed_battles == 17
    assert logger.statuses[-1] == BATTLE_LIMIT_REASON


def test_worker_defers_battle_limit_until_post_fight_cleanup(monkeypatch: pytest.MonkeyPatch) -> None:
    logger = _RecordingLogger()
    visited: list[str] = []

    def fake_state_tree(_emulator: object, _logger: ProcessLogger, state: str, *_args: object) -> str:
        visited.append(state)
        if state == "start":
            for _ in range(SESSION_BATTLE_LIMIT):
                logger.add_completed_battle()
            return "2v2_fight"
        if state == "2v2_fight":
            return "end_fight"
        if state == "end_fight":
            logger.change_status("post-fight result recorded")
            return "switch_account"
        pytest.fail(f"unexpected state after cleanup: {state}")

    monkeypatch.setattr(worker_module, "state_tree", fake_state_tree)
    monkeypatch.setattr(worker_module.time, "monotonic", lambda: 0.0)

    result = _worker(_ShutdownEvent())._run_bot_loop(object(), {}, logger)

    assert result == BATTLE_LIMIT_REASON
    assert visited == ["start", "2v2_fight", "end_fight"]
    assert logger.statuses[-2:] == ["post-fight result recorded", BATTLE_LIMIT_REASON]


def test_worker_exits_at_duration_limit_with_visible_reason(monkeypatch: pytest.MonkeyPatch) -> None:
    logger = _RecordingLogger()
    monotonic_values = iter((100.0, 100.0 + SESSION_DURATION_LIMIT_SECONDS))
    monkeypatch.setattr(worker_module.time, "monotonic", lambda: next(monotonic_values))
    monkeypatch.setattr(worker_module, "state_tree", lambda *_args: "start")

    result = _worker(_ShutdownEvent())._run_bot_loop(object(), {}, logger)

    assert result == TIME_LIMIT_REASON
    assert logger.statuses[-1] == TIME_LIMIT_REASON


def test_worker_preserves_manual_shutdown_without_running_a_state(monkeypatch: pytest.MonkeyPatch) -> None:
    logger = _RecordingLogger()

    def fail_if_called(*_args: object) -> str:
        pytest.fail("state_tree must not run after manual shutdown")

    monkeypatch.setattr(worker_module, "state_tree", fail_if_called)

    result = _worker(_ShutdownEvent(is_set=True))._run_bot_loop(object(), {}, logger)

    assert result is None
    assert logger.statuses == []


def test_parent_watchdog_terminates_blocked_worker_at_duration_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    application = app.BotApplication.__new__(app.BotApplication)
    process = _ParentProcess()
    application.process = process
    application.shutdown_event = _ParentShutdownEvent()
    application.stats_queue = None
    application.last_stats = {}
    application.logger = Logger(stats=None, timed=False)
    application.ui = _ParentUI()
    application.discord_rpc = _ParentDiscord()
    application.discord_rpc_enabled = False
    application._closing = False
    application.session_started_at = 100.0
    monkeypatch.setattr(app.time, "monotonic", lambda: 100.0 + SESSION_DURATION_LIMIT_SECONDS)

    application._poll()

    assert application.process is None
    assert process.terminated is True
    assert application.shutdown_event.was_set is True
    assert application.ui.button_state == "idle"
    assert application.logger.current_status == TIME_LIMIT_REASON


def test_naturally_exited_worker_is_joined_before_reference_is_dropped() -> None:
    process = _ParentProcess(alive=False)
    ui = _ParentUI()

    returned_process, _ = app.handle_process_finished(
        cast("PyClashBotUI", ui),
        cast("WorkerProcess", process),
        Logger(stats=None, timed=False),
    )

    assert process.joined is True
    assert returned_process is None
