from __future__ import annotations

import numpy as np

from pyclashbot.bot.state_detect import check_if_connection_reload_prompt


class _ScreenshotEmulator:
    def __init__(self, image: np.ndarray | None) -> None:
        self.image = image

    def screenshot(self) -> np.ndarray | None:
        return self.image


def _connection_reload_frame() -> np.ndarray:
    image = np.zeros((633, 419, 3), dtype=np.uint8)
    image[237:395, 26:392] = [30, 28, 26]
    # Clash renders the modal action label in a pale blue BGR color. The
    # detector intentionally uses a density instead of matching English text.
    image[355:378:2, 45:115:3] = [255, 230, 203]
    return image


def test_detects_connection_reload_prompt_from_modal_geometry() -> None:
    assert check_if_connection_reload_prompt(_ScreenshotEmulator(_connection_reload_frame()))


def test_rejects_dark_overlay_without_reload_action() -> None:
    image = _connection_reload_frame()
    image[350:385, 35:130] = [30, 28, 26]

    assert not check_if_connection_reload_prompt(_ScreenshotEmulator(image))


def test_rejects_missing_or_wrong_sized_screenshot() -> None:
    assert not check_if_connection_reload_prompt(_ScreenshotEmulator(None))
    assert not check_if_connection_reload_prompt(
        _ScreenshotEmulator(np.zeros((100, 100, 3), dtype=np.uint8)),
    )
