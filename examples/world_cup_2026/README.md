# World Cup 2026 (flagship example)

Real data: 49,521 international matches (1872-2026) and the real 2026
fixture list, 12 groups of 4. Ported from the original single-purpose
World Cup project (`wc2026-elo`) onto the generalized sportelo library.

Source data: [martj42/international_results](https://github.com/martj42/international_results)
(match history + shootouts) and [openfootball/worldcup.json](https://github.com/openfootball/worldcup.json)
(2026 fixtures). Same sources the original project used.

## The name-mismatch bug, generalized

The original project special-cased one team: the results CSV calls the
US men's team "United States", the 2026 fixture list calls it "USA".
Left unmapped, that mismatch would seed a fresh 1500 rating for "USA"
that never inherits its 150-year "United States" history.

Generalizing the project surfaced a **second** instance of the exact same
bug that the original never caught: "Bosnia & Herzegovina" (fixtures) vs
"Bosnia and Herzegovina" (results CSV). Both are now fixed the same way,
in one place: [`data/aliases/soccer.json`](../../data/aliases/soccer.json)
at the repo root, enforced by `TeamRegistry` on every load. See
[`tests/test_world_cup_example.py`](../../tests/test_world_cup_example.py)
for the regression test that fails loudly if a future data refresh
introduces a third one.

## Reproduce it

Run from `examples/world_cup_2026/` after `pip install -e ../..`:

```bash
# 1. Fit Elo ratings on the full 1872-2026 history
sportelo fit \
  --data data/intl_results.csv \
  --columns-file data/columns.json \
  --aliases ../../data/aliases/soccer.json \
  --home-advantage 100 --mov soccer --k-fallback soccer \
  --k-overrides-file data/k_overrides.json \
  --out ratings.json

# 2. No-leakage backtest against 2006-2022 World Cups + calibration diagram
sportelo backtest \
  --data data/intl_results.csv \
  --columns-file data/columns.json \
  --aliases ../../data/aliases/soccer.json \
  --home-advantage 100 --mov soccer --k-fallback soccer \
  --k-overrides-file data/k_overrides.json \
  --targets data/targets.json --draw-model soccer \
  --out backtest_report.html --json backtest.json

# 3. Monte Carlo the real 12-group, 32-team knockout format
#    (top 2 per group + 8 best third-place teams, same as the real event)
sportelo simulate \
  --ratings ratings.json --tournament data/tournament.json \
  --runs 50000 --draw-model soccer --out sim_results.json

# 4. Interactive bracket for the real, already-known round of 16
sportelo build-bracket \
  --ratings ratings.json --seeds data/round_of_16_seeds.json \
  --round-labels data/round_of_16_labels.json \
  --title "World Cup 2026" --out bracket.html
```

These commands haven't been run in this environment (no Python
interpreter was available when this example was built -- see the repo
README). Every data file and JSON spec above is real; run the four
commands after installing Python 3.10+ to generate `ratings.json`,
`backtest_report.html`, `sim_results.json`, and `bracket.html`.
