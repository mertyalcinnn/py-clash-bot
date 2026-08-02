# Tactical Placement Quality

status: resolved

## Current Focus

Trace the latest Trophy Road decisions from recognized hand/threat state through role selection and placement coordinates. Separate defects from strategy-policy choices before changing behavior.

## Symptoms

- User reports spells being cast on the enemy tower without useful troop value.
- User reports Battle Healer being deployed in front as the first attacker.
- User reports weak defensive responses.
- User reports that after taking one enemy tower, attacks begin from the bot's rear king-tower area instead of exploiting the opened lane.

## Hypotheses

1. Spell cards share generic troop placement logic, so tower chip is legal even when no enemy-unit target is confirmed.
2. Battle Healer is classified as generic support and quiet-state policy permits support to initiate a push.
3. Placement logic has no destroyed-tower/king-tower state, so post-tower actions reuse rear support coordinates.
4. Defensive holds are caused by affordability/card-compatibility filtering rather than failure to detect threats.

## Eliminated

None yet.

## Evidence

- User reproduction report received 2026-08-02 during live Trophy Road run.
- Live log confirms quiet-state `support with battle_healer` at 02:57:00; `choose_action` explicitly prefers support before push for the first 90 seconds, so Battle Healer can initiate an attack with no friendly push.
- All spell groups use fixed enemy-side lane coordinates (`lane_spell`/`reactive_spell` around y=185, `large_spell` around y=196); placement receives only a lane, not detected enemy coordinates. Therefore a defensive Zap/Fireball can hit a tower while missing the threatening troops.
- `PolicyState` and `BattleObservation` contain no princess-tower alive/destroyed state. Placement therefore cannot distinguish an opened lane and always uses the original rear/support coordinates.
- The defensive capability catalog intentionally covers only a subset of cards. For `mixed` or `unknown` threats, the policy additionally rejects every defender that cannot target both air and ground, explaining repeated live `no defensive card compatible` holds.

## Resolution

Implemented and regression-tested:

- spells require and use a temporally confirmed enemy-unit center;
- Battle Healer cannot initiate a quiet push but can support an existing push;
- troop defense uses a forward defensive lane instead of rear support coordinates;
- active-push support uses a forward support lane;
- unknown ground pressure can use a verified ground defender;
- enemy tower-region changes require three consecutive frames;
- user-selected adaptive strategy C pressures the opened lane at 8+ elixir and otherwise targets the intact tower lane.

Verification: 160 passed, 15 deselected; lint passed; type-check passed with 5 pre-existing Tkinter warnings; macOS app/DMG build passed. Packaged live smoke reached Trophy Road and cast defensive Zap at detected unit position `(116, 212)` rather than the prior fixed tower-lane coordinate.
