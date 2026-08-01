# Trophy Road app crash

## Current Focus

Status: resolved

hypothesis: Confirmed and repaired.
test: Completed offline suite, type-check, lint, macOS package build, and live packaged Trophy Road run beyond the three-minute refresh boundary.
expecting: Met.
next_action: None; session resolved.

## Symptoms

- User reports that the bot crashed immediately after the Trophy Road-enabled build was opened.
- macOS generated `py-clash-bot-2026-08-01-175144.ips`.
- Orphaned multiprocessing resource-tracker/worker processes remain after GUI exits.

## Hypotheses

1. OpenCV DNN native code crashes while loading or running both large ONNX models in the packaged worker.
2. The packaged worker exceeds memory limits when both 167 MiB models run during Trophy Road inference.
3. A Python exception escapes the worker or GUI queue path and terminates the application.

## Eliminated

- hypothesis: OpenCV DNN/KataCR crashes while loading or running ONNX inference.
  evidence: Both macOS crash reports terminate inside Tcl/Tk calls; neither crashing stack contains OpenCV or DNN frames.
  timestamp: 2026-08-01T18:00:00+03:00
- hypothesis: The process is terminated by model memory pressure.
  evidence: Reports identify EXC_BAD_ACCESS (SIGSEGV/SIGBUS) at invalid Tcl addresses, not jetsam or out-of-memory termination.
  timestamp: 2026-08-01T18:00:00+03:00
- hypothesis: An uncaught Python exception closes the GUI.
  evidence: Application logs end without a traceback while macOS records a native Tcl crash.
  timestamp: 2026-08-01T18:00:00+03:00

## Evidence

- Two separate crash reports exist at 17:36 and 17:51.
- Two pairs of orphaned packaged child processes are still running.
- The 17:51 report faults on the main thread in `Tcl_AfterObjCmd` / `Tkapp_Call` / `AfterProc`.
- The 17:36 report faults on a Python background thread in `Tcl_EvalObjv` / `Tkapp_Call` while the main thread is also in Tk `AfterProc`.
- `PyClashBotUI._refresh_recordings_size` starts a daemon thread whose worker directly invokes `self.after(0, ...)`.
- The refresh interval is three minutes; observed crashes occurred approximately 9 and 27 minutes after launch, both interval multiples.
- Process inspection found two orphan packaged workers (73602 and 85793) plus their resource trackers (73601 and 85792), both issuing concurrent `hd-adb ... screencap` calls against the same BlueStacks instance.
- The four orphan py-clash-bot processes were explicitly terminated before verification.

## Resolution

root_cause: Tkinter/Tcl is accessed from the recordings-size background thread via `self.after`, causing native macOS Tk memory faults rather than a catchable Python exception.
fix: The recordings-size worker now writes results to `SimpleQueue`; a 250 ms callback created on the UI thread drains the queue and performs label updates. Existing orphan worker pairs were terminated.
verification: 137 offline tests passed (15 emulator tests deselected); type-check exited 0 with five pre-existing ttkbootstrap warnings; all nine lint hooks passed; macOS app and DMG built; packaged GUI remained open beyond 3:29 while one Trophy Road battle completed and the next was active; one GUI/worker pair and one BlueStacks process remained; no new crash report appeared.
files_changed: [pyclashbot/interface/ui.py, tests/test_ui_thread_safety.py]
