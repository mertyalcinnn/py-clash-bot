# Trophy Road Win-Rate Regression

Status: verifying (correct-account live run pending)

## Current Focus

Targeted repairs are packaged and behaviorally verified. A comparable win-rate
run is pending because BlueStacks switched from the reported account to a
different low-trophy account.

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
