"""Pure tests for estimating current battle elixir from one screenshot."""

import numpy as np

from pyclashbot.bot.state_detect import ELIXIR_COLOR, ELIXIR_COORDS, count_elixir_in_frame


def test_count_elixir_in_frame_returns_highest_filled_segment() -> None:
    frame = np.zeros((633, 419, 3), dtype=np.uint8)
    for y, x in ELIXIR_COORDS[:6]:
        frame[y, x] = ELIXIR_COLOR

    assert count_elixir_in_frame(frame) == 6


def test_count_elixir_in_frame_returns_zero_for_empty_bar() -> None:
    frame = np.zeros((633, 419, 3), dtype=np.uint8)

    assert count_elixir_in_frame(frame) == 0
