from unittest.mock import Mock

from pyclashbot.bot import nav


def test_wait_for_main_menu_retries_when_first_detection_is_transient(monkeypatch):
    """A delayed post-battle overlay must not turn a transient menu into a restart."""
    menu_detections = iter([True, False, False, True, True])
    monkeypatch.setattr(nav, "check_if_on_clash_main_menu", lambda _emulator: next(menu_detections))
    monkeypatch.setattr(nav, "check_for_trophy_reward_menu", lambda _emulator: False)
    monkeypatch.setattr(nav, "check_if_on_clan_voyage", lambda _emulator: False)
    monkeypatch.setattr(nav.time, "sleep", lambda _seconds: None)
    monkeypatch.setattr(nav.random, "randint", lambda _start, _end: 1)

    assert nav.wait_for_clash_main_menu(Mock(), Mock(), timeout=10) is True
