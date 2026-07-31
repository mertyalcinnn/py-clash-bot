from types import SimpleNamespace
from unittest.mock import patch

from pyclashbot.emulators.bluestacks import BlueStacksEmulatorController


def _controller() -> BlueStacksEmulatorController:
    controller = BlueStacksEmulatorController.__new__(BlueStacksEmulatorController)
    controller.emulator_executable_path = "/Applications/BlueStacks.app/Contents/MacOS/BlueStacks"
    controller.internal_name = "Rvc64_1"
    return controller


@patch("pyclashbot.emulators.bluestacks.is_macos", return_value=True)
@patch("pyclashbot.emulators.bluestacks.subprocess.run")
def test_macos_running_detection_accepts_process_without_instance_argument(run, _is_macos):
    run.return_value = SimpleNamespace(
        returncode=0,
        stdout="42815 /Applications/BlueStacks.app/Contents/MacOS/BlueStacks\n",
    )

    assert _controller()._is_this_instance_running() is True


@patch("pyclashbot.emulators.bluestacks.is_macos", return_value=True)
@patch("pyclashbot.emulators.bluestacks.subprocess.run")
def test_macos_running_detection_rejects_unrelated_process(run, _is_macos):
    run.return_value = SimpleNamespace(returncode=1, stdout="")

    assert _controller()._is_this_instance_running() is False


@patch("pyclashbot.emulators.bluestacks.is_macos", return_value=True)
@patch("pyclashbot.emulators.bluestacks.subprocess.run")
def test_macos_stop_targets_executable_when_process_has_no_instance_argument(run, _is_macos):
    controller = _controller()

    controller.stop()

    run.assert_called_once_with(
        ["pkill", "-f", controller.emulator_executable_path],
        check=False,
    )
