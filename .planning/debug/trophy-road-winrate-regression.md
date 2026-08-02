# Trophy Road Win-Rate Regression

Status: detector v2 live gate failed; broader current-client semantics required

## Current Focus

Reopened against the completed Yosssho safety-account session. Determine why
the latest 10 completed Trophy Road battles produced five tracked wins, four
tracked losses, and one result-navigation failure before changing strategy.

## Symptoms

- User reports the overnight bot is at 2 wins and 7 losses and plays worse.
- Runtime log `2026-08-02_03-37.txt` confirms the first nine completed results:
  loss, loss, loss, win, loss, loss, loss, win, loss.
- All nine fights completed without a crash, so this is decision quality rather
  than process stability.
- The log contains many `unknown/unknown ... holding` and reserve-related hold
  decisions, while exact-counter reasons are not visible in the first nine games.

## Hypotheses

1. Quiet-state and support reserves cause systematic elixir under-spending, so
   the bot fails to create or reinforce enough pressure despite available cards.
2. Coarse lane-activity fallback produces false threats when KataCR has no
   confirmed enemy, making the policy hold or defend harmless visual changes.
3. Exact enemy identity is discarded by temporal confirmation or source-card
   ambiguity, preventing the new exact-counter table from affecting live play.
4. Card selection is reasonable but fixed placement targets are tactically poor,
   so counters deploy too late/far or pushes begin from the wrong depth.

## Eliminated

- Hypothesis 1: reserve holding is not the differentiator. Wins averaged 50.5
  reserve-hold decisions and losses averaged 49.0 in the regressed session.
- Hypothesis 3 as the primary cause: exact matching occurred only four times in
  the first nine games, too rarely to explain the broad behavior change alone.

## Evidence

- Strong: nine sequential logged results reproduce the reported 2/7 record.
- Strong: every match reaches `Fight complete` and result tracking, eliminating
  crashes/restart failures as the win-rate cause.
- Strong: the prior packaged session (`02-16`) produced 7 wins / 2 losses, while
  the new package produced 2 wins / 7 losses on the same account/deck.
- Strong: the intervening `d59fb7a8` change relaxed unknown-threat compatibility
  from air+ground to ground-only. The regressed session consequently deployed
  ground-only Barbarians against `unknown/unknown` 17 times; the prior session
  did so zero times.
- Strong: the same change applies enemy-side pocket placement to every selected
  card. Live logs show that Hog used it nine times as intended, but Wizard and
  Barbarian Hut also used it once each.
- Strong: the exact table currently calls Zap/Arrows exact counters to a live
  Skeleton Barrel, even though those spells are intended for the spawned swarm
  and are mistimed when aimed at the airborne barrel position.

## Resolution

root_causes:

1. Unknown threats were treated as ground threats, enabling 17 logged
   ground-only Barbarian deployments even though the source could be airborne.
2. Enemy-pocket placement was applied to any quiet card, producing live pocket
   deployments of Wizard and Barbarian Hut instead of only direct runners.
3. Skeleton Barrel's table ranked spawn-cleanup spells while the detected live
   target was still the airborne barrel.
4. The session limit fired immediately after fight-loop completion, before the
   tenth post-fight result/cleanup state.

fixes:

- Unknown threats require a defender that targets both air and ground.
- Pocket placement is restricted to the `bridge_rush` group.
- Skeleton Barrel exact counters are live-barrel defenders; Zap/Arrows removed.
- Session limits defer through `2v2_fight`/`end_fight` cleanup states.

verification: Focused battle policy, matchup, and session-limit tests pass. The
full suite passes 173 tests with 15 emulator tests deselected; all 9 lint hooks
pass; type-check exits 0 with 5 known Tkinter stub warnings; macOS app/DMG build
passes. The first clean packaged Trophy Road match completed as a win, returned
to the main menu, recorded the result, and contained none of the three invalid
live-action patterns. A second fight also completed without those patterns, but
its trophy milestone overlay blocked result lookup. Visual inspection then
proved this session was on `Yosssho` at 60 trophies, not the intended `Yohobo`
account previously shown at 1738 trophies. The bot was stopped immediately;
these low-trophy wins are not used as evidence of a Yohobo win-rate recovery.

## Reopened Evidence — Yosssho 10-Battle Session

- Strong: the worker is idle at the configured 10-battle limit, so analysis does
  not interrupt a live match.
- Strong: the session from 09:29 through 10:16 contains five tracked wins, four
  tracked losses, and one completed fight whose result was lost during a
  post-fight restart.
- Strong: across those ten fights, the most frequent policy output is
  `Left-lane unknown/unknown ... holding` (433 decisions), followed by quiet
  reserve holding (226 decisions). This is the current investigation target,
  not yet a proven root cause.

## Reopened Hypotheses

1. Persistent coarse left-lane activity remains elevated after the real threat
   has disappeared, suppressing offense for long stretches.
2. The hand detector frequently reports no compatible affordable defender even
   at high elixir, so the policy holds instead of cycling or counter-pushing.
3. Defensive placement is too shallow or too late, making otherwise compatible
   counters ineffective.
4. Losses correlate with specific card/placement choices rather than holding;
   aggregate hold counts alone may be misleading.

## Reopened Findings

- Eliminated hypothesis 1 as the primary differentiator: tracked wins held on
  82.3% of decision frames and tracked losses on 80.3%. Reducing reserves or
  forcing more random plays is not supported by this session.
- Strong: the latest loss was opened as an in-game replay. On a frame visibly
  containing the opponent's Skeleton Army, the installed KataCR v0.7.13 model
  emitted `tesla-evolution` at 0.901 confidence for that cluster and the threat
  layer returned `no supported enemy`. Lowering confidence exposed only a
  0.379 `skeleton` detection with the wrong friendly `belong` value; threshold
  tuning cannot repair the semantic error.
- Strong: upstream KataCR documents the installed detectors as the May 2024
  v0.7.13 weights. The live client and arena art are from 2026, so model output
  parity does not establish current-client recognition accuracy.
- Strong: Yosssho's only clear win condition, Giant, was played in only two of
  the ten completed fights. Both were tracked wins. Giant was absent from all
  four tracked losses because the policy treats Giant, Knight, and Mini P.E.K.K.A
  as equivalent generic `bridge_line` pushes and usually selects a cheaper slot.
- Moderate: the replay/battle log shows Yosssho is also card-level disadvantaged
  in the latest loss. Strategy can improve decisions but cannot guarantee a high
  ladder win rate against higher-level cards.

## Selected Policy — Giant Beatdown

The user selected the Giant beatdown option: prioritize Giant at high elixir,
deploy it from the back, and reserve the first affordable ranged/air support
card for the same lane. Knight, Mini P.E.K.K.A, and Battle Healer no longer
initiate quiet attacks; their defensive and counter-push roles remain intact.
The existing three-elixir quiet reserve and defense-first ordering are
unchanged. Exact card-counter reliability remains a separate current-client
detector/retraining track; the 2024 KataCR weights cannot be made accurate by a
threshold-only change.

## Giant Beatdown Simulation

- Exhaustive: all 1,680 ordered four-card hands from Yosssho's eight-card deck
  were evaluated at ten elixir in both early and late quiet-battle phases.
- Giant starts in 840/1,680 hands (50.0%), exactly every hand containing Giant;
  the prior policy started Giant in 40/1,680 early hands (2.4%) and 520/1,680
  late hands (31.0%).
- Quiet Knight and Mini P.E.K.K.A starts are both zero after the change.
- For all 744 Giant-start hands containing an affordable support card, the next
  decision supports the recorded Giant lane.

## Giant Beatdown Verification

- Focused policy/capability/cost/matchup/fight tests: 78 passed.
- Full offline suite: 179 passed, 15 emulator tests deselected.
- All pre-commit lint hooks passed.
- Type-check exited zero with the five pre-existing Tkinter stub warnings.
- Fresh macOS app and DMG build completed successfully.
- Live gate completed on Yosssho only; the main account was not used.

## Giant Beatdown Live Result — Yosssho

- All ten Trophy Road results were tracked: four wins and six losses. This did
  not improve on the five-win/four-loss/one-unknown baseline and must not be
  presented as a win-rate recovery.
- The account moved from 385 to 419 trophies despite the 4/6 record. The fixed
  ten-battle limit fired only after the final result/cleanup state and the bot
  returned to Idle.
- The policy started nine Giant pushes and completed six explicit same-lane
  support actions. Giant was present in seven matches: four wins and three
  losses. The three matches with no Giant start were all losses.
- Completed same-lane support alone did not separate outcomes: three supported
  matches won and three lost. Giant priority is directionally useful, but it is
  not sufficient to repair overall play quality.
- Persistent `unknown/unknown` threat periods recurred across the live run and
  repeatedly interrupted Giant support or prevented a Giant window entirely.
  This agrees with the replay proof that the May 2024 KataCR model semantically
  misclassifies current-client units; changing policy thresholds again would
  hide rather than fix that defect.

## Remaining Blocker

A current-client troop detector (updated weights or a locally retrained model
with current arena/card captures) must replace the stale KataCR dependency
before exact counter selection and attack/defense timing can be claimed as
reliable. The Giant beatdown behavior is implemented and verified, but the live
win-rate acceptance oracle failed.

## Detector V2 Investigation

The user authorized the current-client detector/retraining track after the
failed 4W/6L Giant live gate.

### Constraints

- Preserve the Giant policy, defense-first ordering, and existing elixir
  reserves.
- Keep inference local; do not require a hosted API or upload battle frames.
- Never use pseudo-label accuracy as the acceptance oracle. Train, validation,
  and final eval samples must be separated and the eval must reject an
  obviously wrong detector.
- Use only Yosssho for any trophy-bearing validation.

### Initial Evidence

- No recorded fight packs or labeled current-client dataset exists locally;
  recording was disabled during the prior live session.
- The only installed artifacts are the two KataCR v0.7.13 ONNX models.
- The public 2025 Roboflow candidate reports 65.5% mAP@50 and 58.7% recall,
  acknowledges inaccurate annotations, and requires an API key for hosted
  inference. It is not a reliable local replacement.
- No newer downloadable KataCR detector weights were found. The current runtime
  already isolates unit inference behind the `UnitDetector` protocol, so a v2
  detector can be evaluated and rolled back without changing battle policy.

### Hypotheses

1. Strong: temporal/spatial validity checks can reject impossible stale-model
   labels (for example, a moving object classified as a static Tesla) before
   they become exact counter inputs.
2. Moderate: motion direction across current-client frames can repair a subset
   of wrong `belong` predictions without guessing ownership from screen half.
3. Unproven: a locally trained current-client model can exceed the stale model;
   this cannot be tested until a leakage-safe labeled dataset exists.

### Detector V2 Root Cause

The stale detector usually recognizes the rendered Giant label, but ownership
is unstable across adjacent frames. In one current-client development sequence,
the same visibly red Giant moved downward while raw `belong` flipped repeatedly
between friendly and opponent. The threat layer consequently discarded a real
enemy in some frames and interpreted friendly units as enemies in others.

### Detector V2 Implementation

- The raw ONNX confidence floor is 0.30, but outputs below 0.70 are withheld
  until a same-label spatial track proves team from two consistent vertical
  movement steps.
- Downward motion resolves opponent and upward motion resolves friendly.
- Resolved ownership persists while a unit stops to attack; two consistent
  opposite steps are required to replace it.
- Tracks expire after missed frames and are reset between evaluation sequences
  and battles.
- The battle policy, Giant priority, defense-first ordering, and elixir reserves
  are unchanged.

### Detector V2 Offline Gate

- Development (`is` replay): legacy Giant recall 14/23 (60.9%), motion-aware
  recall 20/23 (87.0%); both produced 0/10 false-positive friendly-only frames.
- Independent validation Giant sequence (`ONL!1 TYmir Rei`): both modes reached
  14/16 Giant recall (87.5%).
- Independent friendly-only sequence (`Jonjon`): legacy mode produced 3/16
  false-positive threat frames (18.75%); motion-aware mode produced 0/16 (0%).
- Acceptance thresholds were fixed before the validation run at least 80%
  card recall and at most 5% negative-frame false positives. The legacy mode
  fails; detector v2 passes.
- Hashes, labels, split identities, and thresholds are versioned in
  `docs/detector-v2-eval.json`; captured frames remain outside Git in the local
  application-data dataset directory.

### Remaining Gate

Offline Giant ownership acceptance passed, but it did not establish broad card
identity accuracy. The controlled Yosssho run below failed, so detector v2 is an
incremental ownership safety layer rather than a live-verified perception
replacement. No main-account run is permitted.

### Detector V2 Live Gate — Failed

- The fresh packaged app completed six tracked Yosssho Trophy Road matches with
  two wins and four losses (`loss, loss, loss, win, loss, win`). This is below
  the prior five-win/four-loss/one-unknown baseline and rejects a win-rate
  recovery claim.
- Across the six tracked matches, 807/988 tactical observations held (81.7%) and
  343/988 were still `unknown/unknown` (34.7%). The live bottleneck therefore
  remains semantic coverage, despite the offline ownership improvement.
- The detector produced 134 `ground/ground_swarm` and 45 `air/air_swarm`
  observations, and six exact ground-tank counter actions. Current-client
  categories are reaching policy, but not consistently enough to sustain
  offense or identify all counters.
- Only one Giant push and one same-lane Giant support were started in the six
  tracked matches. Persistent defensive/unknown state still suppresses the
  verified Giant policy.
- Runtime lifecycle, ADB capture, result recording, and Trophy Road selection
  remained stable; no application or worker crash occurred during the six
  tracked matches.
- The early-stop attempt could not use macOS UI automation because Accessibility
  permission was denied. The worker was terminated after the sixth cleanup, but
  a seventh match had already started in the short state transition. That match
  finished without bot actions as a loss, was manually returned to the main
  menu, and is excluded from detector win-rate evidence.
- Yosssho started at 347 trophies and is parked safely on the main menu at 340.
  The worker is stopped; the GUI remains open.

### Next Required Detector Evidence

A broader labeled current-client set must cover at minimum ground swarms,
air swarms, tanks, building rushers, and ranged support across separate matches.
Per-card/archetype recall and false-positive gates must pass before another
trophy-bearing run. Giant-only recall must not be used as a proxy for complete
counter-selection accuracy.
