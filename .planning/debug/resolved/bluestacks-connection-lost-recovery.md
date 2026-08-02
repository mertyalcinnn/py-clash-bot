# BlueStacks Connection-Lost Recovery

Status: resolved

## Current Focus

The packaged bot recovered from repeated connection interruptions, reached the
main menu, and entered a Trophy Road battle. No further action is pending.

## Symptoms

- Packaged app started with `--start` at 2026-08-02 03:26.
- Startup never reported the main menu or a Trophy Road battle.
- Runtime log repeatedly captured a 419x633 screenshot and tapped `(35, 405)`.
- At 03:31 the bot timed out with "BlueStacks 5 is not ready" and stopped.
- A direct ADB screenshot after the timeout shows the game open behind a
  connection-lost modal whose actionable control is `RELOAD` near `(74, 368)`.

## Hypotheses

1. The startup recovery state has no detector for the connection-lost modal,
   so its generic dismissal action repeatedly targets the wrong coordinate.
2. A reload detector exists, but its screenshot/device coordinate conversion
   maps the intended control to `(35, 405)` incorrectly.
3. A reload asset/detector exists, but the current UI variant fails its image
   threshold and incorrectly falls through to generic recovery.

## Eliminated

- Hypothesis 2: `(35, 405)` is a literal generic fallback in
  `BlueStacksEmulatorController.restart`; no coordinate conversion produced it.
- Hypothesis 3: no connection/reload detector or image asset existed in the
  restart flow, so there was no matcher whose threshold could fail.

## Evidence

- Strong: `/tmp/pyclashbot-live.png` directly shows the connection-lost modal.
- Strong: `2026-08-02_03-26.txt` records repeated successful ADB taps at
  `(35, 405)` followed by the five-minute main-menu timeout.
- Strong: source inspection shows the restart loop only recognizes the main
  menu and clan-voyage popup before falling through to `(35, 405)`.
- Strong: the new geometry/color-density detector returns `True` against the
  exact captured runtime screenshot; its focused tests pass 3/3.

## Resolution

root_cause: The BlueStacks startup loop had no state for Clash's blocking
connection-reload modal and immediately spammed a generic deadspace coordinate.
fix: Detect the localized reload action through stable modal geometry/color,
tap its action coordinate, allow four seconds for reload, and rate-limit the
generic fallback to one tap per second.
verification: The exact captured popup is detected; 3/3 focused recovery tests
and the 170-test offline suite pass; all lint/type/build gates pass. In the
packaged live run the recovery branch tapped `(75, 368)` five times, then logged
main-menu detection at 03:39:11, started Trophy Road at 03:39:17, and detected
the live battle at 03:39:27. The fight completed at 03:42:27 after about 22
card plays and returned to the main menu at 03:42:45 without a crash.
