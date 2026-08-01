"""Regression tests for Tk calls crossing worker-thread boundaries."""

from collections.abc import Callable
from queue import SimpleQueue
from types import SimpleNamespace
from typing import Any, cast

from pyclashbot.interface import ui as ui_module


class _ImmediateThread:
    def __init__(self, *, target: Callable[[], None], daemon: bool) -> None:
        self._target = target
        self.daemon = daemon

    def start(self) -> None:
        self._target()


class _RecordingPathVar:
    def get(self) -> str:
        return "/tmp/recordings"


def test_recordings_size_worker_queues_result_without_calling_tk(monkeypatch) -> None:
    results: SimpleQueue[float] = SimpleQueue()
    fake_ui = SimpleNamespace(
        recording_folder_path_var=_RecordingPathVar(),
        _recordings_size_results=results,
        after=lambda *_args: (_ for _ in ()).throw(AssertionError("worker called Tk")),
        _set_recordings_size_text=lambda _gb: None,
    )
    monkeypatch.setattr(ui_module.threading, "Thread", _ImmediateThread)
    monkeypatch.setattr(ui_module, "recordings_total_bytes_all_locations", lambda **_kwargs: 2 * 1024**3)

    ui_module.PyClashBotUI._refresh_recordings_size(cast("Any", fake_ui))

    assert results.get_nowait() == 2.0


def test_recordings_size_results_are_applied_and_poll_rearmed_on_ui_thread() -> None:
    results: SimpleQueue[float] = SimpleQueue()
    results.put(1.25)
    displayed: list[float] = []
    after_calls: list[tuple[int, object]] = []
    next_poll = object()
    fake_ui = SimpleNamespace(
        _recordings_size_results=results,
        _set_recordings_size_text=displayed.append,
        _poll_recordings_size_results=next_poll,
        after=lambda delay, callback: after_calls.append((delay, callback)),
    )

    ui_module.PyClashBotUI._poll_recordings_size_results(cast("Any", fake_ui))

    assert displayed == [1.25]
    assert after_calls == [(ui_module._RECORDINGS_SIZE_POLL_MS, next_poll)]
