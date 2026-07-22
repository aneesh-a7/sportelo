# NFL (regular season + full playoff predictor)

Third sport on the same library. This one exercises two capabilities the
soccer and NBA examples don't:

1. **Regular-season predictor** off a real, unbalanced schedule (the NFL
   doesn't play a round robin), producing projected win totals.
2. **Full playoff predictor** with the real NFL bracket shape: 7 seeds per
   conference, a first-round bye for each 1 seed, reseeding after every
   round, two conference brackets feeding a neutral-site championship.

Real data: every NFL game from 1999 through the 2025 season (7,276 played
games) from [nflverse/nfldata](https://github.com/nflverse/nfldata) (Lee
Sharpe's `games.csv`). Zero new dependencies: still pure standard library.

## Relation to the two models this was based on

This feature was requested using two existing NFL ML projects as
references:

- [connor-create/brady-algorithm-2](https://github.com/connor-create/brady-algorithm-2)
  — TensorFlow neural nets over QB career stats and team defensive stats
  pulled from play-by-play data.
- [ethan-dinh/NFL-Prediction](https://github.com/ethan-dinh/NFL-Prediction)
  — an sklearn ensemble (Logistic Regression + Random Forest + XGBoost,
  soft-voting + isotonic calibration) over betting-market features,
  selected by RFE.

Both are heavier supervised-ML pipelines. sportelo stays deliberately
zero-dependency and Elo-based (see the repo README's design notes), so
this example doesn't port their model code. What it borrows is their
*framing* of the problem:

- **Home-field advantage as an explicit, tunable term** (both projects
  treat home/away as a first-class feature). Here it's a 48-point Elo bump
  applied only to the home/higher-seeded side, dropped for the neutral-site
  Super Bowl. 48 Elo points is roughly the ~2.5-point home edge those
  models learn from the data.
- **Calibration over raw accuracy as the headline metric** (the
  NFL-Prediction abstract leads with a calibrated classifier and bet-level
  outcomes, not accuracy). sportelo's backtest reports Brier score against
  a favorite-only and a coin-flip baseline plus a reliability curve, the
  same idea without the betting layer.
- **Playoff-game weighting** (both weight postseason games differently).
  Here that's a K-factor bump for playoff rounds (`data/k_overrides.json`).

The QB/defense feature engineering that makes those projects strong is
genuinely out of scope for a team-level Elo model, and the README says so
rather than pretending Elo subsumes it.

## The name-mismatch bug, third instance

The World Cup example fixed two silent team-name mismatches; the NBA one
found none. The NFL data has a different flavor of the same bug:
**relocated franchises**. The Rams are `STL` before 2016 and `LA` after;
the Chargers are `SD` then `LAC`; the Raiders are `OAK` then `LV`. Left
unmapped, a franchise's Elo history would reset the year it moved cities.
[`data/../../data/aliases/nfl.json`](../../data/aliases/nfl.json)
canonicalizes each old code onto the current one so the rating carries
across the move, and
[`tests/test_nfl_example.py`](../../tests/test_nfl_example.py) asserts all
35 historical codes collapse to exactly the 32 current franchises.

## Reproduce it

Run from `examples/nfl/` after `pip install -e ../..`. The two derived
CSV slices (`nfl_games_through_2024.csv`,
`nfl_games_thru_2025reg.csv`) are the full file with later games removed,
so each projection below is leak-free: the model only ever sees games
played before the thing it's projecting.

```bash
# 1. Fit Elo on all history, home-field advantage baked in
sportelo fit --data data/nfl_games.csv --columns-file data/columns.json \
  --aliases ../../data/aliases/nfl.json --neutral-values Neutral \
  --k-factor 20 --k-overrides-file data/k_overrides.json \
  --home-advantage 48 --out ratings.json

# 2. No-leakage backtest, 2020-2025 seasons + calibration diagram
sportelo backtest --data data/nfl_games.csv --columns-file data/columns.json \
  --aliases ../../data/aliases/nfl.json --neutral-values Neutral \
  --k-factor 20 --k-overrides-file data/k_overrides.json \
  --home-advantage 48 --targets data/targets.json --draw-model nfl \
  --out backtest_report.html --json backtest.json

# 3. REGULAR-SEASON PREDICTOR: fit through 2024, project the real 2025
#    schedule to expected win totals (--no-neutral applies home field)
sportelo fit --data data/nfl_games_through_2024.csv --columns-file data/columns.json \
  --aliases ../../data/aliases/nfl.json --neutral-values Neutral \
  --k-factor 20 --k-overrides-file data/k_overrides.json \
  --home-advantage 48 --out ratings_pre2025.json

sportelo simulate --ratings ratings_pre2025.json --tournament data/season_2025.json \
  --runs 10000 --no-neutral --draw-model nfl --out season_2025_projection.json

# 4. PLAYOFF PREDICTOR: fit through the 2025 regular season only, then
#    simulate the real 2025 bracket (higher seed hosts each round)
sportelo fit --data data/nfl_games_thru_2025reg.csv --columns-file data/columns.json \
  --aliases ../../data/aliases/nfl.json --neutral-values Neutral \
  --k-factor 20 --k-overrides-file data/k_overrides.json \
  --home-advantage 48 --out ratings_2025_playoffs_entry.json

sportelo simulate --ratings ratings_2025_playoffs_entry.json \
  --tournament data/playoffs_2025.json --runs 20000 --no-neutral \
  --out playoffs_2025_projection.json
```

## What the numbers looked like

Verified by actually running the four commands above:

- **Backtest (2020-2025):** 59.7% winner accuracy, Brier 0.488 vs. a
  favorite-only baseline of 0.806 and coin-flip 0.667. Sixty-ish percent
  is right where public NFL Elo models land; the model earns its keep on
  the Brier gap, not on accuracy.
- **2025 regular-season projection (leak-free):** Kansas City on top at
  13.6 projected wins and a 46% shot at the league's best record, Buffalo
  and Philadelphia next.
- **2025 playoff projection (leak-free):** the two 1 seeds with byes,
  Seattle (21%) and Denver (16%), lead the field, exactly the shape you'd
  expect from a model that rewards a bye and home hosting.

## Reading the playoff output

`champion_odds` is each team's probability of winning the Super Bowl.
`stage_odds` is where each team's run *ended* (mutually exclusive across
`wildcard` / `divisional` / `conference_championship` / `won_conference`
(lost the Super Bowl) / `champion`, summing to 1 per team), so a 1 seed
shows `wildcard: 0.00` because a bye means it can never be eliminated
there. Probability of *reaching* the Super Bowl is
`won_conference + champion`.

The interactive HTML bracket (`sportelo build-bracket`) is only for fixed,
power-of-two brackets like the World Cup round of 16; the NFL's 7-seed
reseeding-with-byes bracket has no fixed slots, so its deliverable is the
`simulate` odds JSON above, not a clickable bracket.

Same caveat as the other examples: the projections above are an
illustration of the toolkit on real data, not a betting service.
