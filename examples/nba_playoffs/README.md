# NBA Playoffs (second reference implementation)

Proves the toolkit generalizes past soccer: same `EloEngine`, same
`SingleElimFormat`, same Monte Carlo and calibration code, a different
sport with best-of-7 series instead of single games and no draws.

## What the data is (and isn't)

Real, verified playoff series results for 2019-2024 (90 series across 6
postseasons), cross-checked against Basketball-Reference after an initial
pull turned up two wrong scores (2021 West Finals, 2023 East bracket) --
corrected here, noted so nobody trusts this blindly either.

This is **series-level, postseason-only** data: 90 rows, not 90 * ~90
individual playoff games and nothing from the ~1,230-game regular season
each year. That's deliberately lighter than the soccer example (see
`HANDOFF.md` section 8: "a few recent seasons is enough to prove the
format works, doesn't need to match soccer's depth") -- but it means
Elo entering a season only reflects *prior playoff* performance, not true
roster strength. The 2019 season has no prior data at all (every team
starts at 1500), so it's excluded from the backtest below; 2020-2024 each
have at least one prior postseason to draw on, still thin. Read the
backtest numbers as a genericity demo, not a strong predictive claim --
the honest version of what section 8 asked for.

Margin of victory here is series score (4-1, 4-3, ...), not individual
game margins, so `--mov` is left at its default `none`.

## The real 2024 bracket, reproduced structurally

`tournament_2024.json`'s 16 seeds are ordered so `SingleElimFormat`'s
plain "pair consecutive seeds" rule reproduces the actual 2024 playoff
bracket exactly -- round 1 matchups, which round-2 winners meet, all the
way to the real Finals matchup (Celtics vs. Mavericks). Verified by hand
against every round's real result.

## Reproduce it

Run from `examples/nba_playoffs/` after `pip install -e ../..`:

```bash
# 1. Fit Elo on the full 2019-2024 history
sportelo fit \
  --data data/nba_playoffs_2019_2024.csv \
  --aliases ../../data/aliases/nba.json \
  --k-factor 20 --k-overrides-file data/k_overrides.json \
  --out ratings.json

# 2. No-leakage backtest, 2020-2024 (2019 has no prior data to freeze)
sportelo backtest \
  --data data/nba_playoffs_2019_2024.csv \
  --aliases ../../data/aliases/nba.json \
  --k-factor 20 --k-overrides-file data/k_overrides.json \
  --targets data/targets.json \
  --out backtest_report.html --json backtest.json

# 3. Leak-free forecast of the real 2024 bracket: fit on 2019-2023 only,
#    then simulate/render the *actual* 2024 structure forward
sportelo fit \
  --data data/nba_playoffs_2019_2023.csv \
  --aliases ../../data/aliases/nba.json \
  --k-factor 20 --k-overrides-file data/k_overrides.json \
  --out ratings_pre2024.json

sportelo simulate \
  --ratings ratings_pre2024.json --tournament data/tournament_2024.json \
  --runs 20000 --out sim_2024.json

sportelo build-bracket \
  --ratings ratings_pre2024.json --tournament data/tournament_2024.json \
  --title "NBA Playoffs 2024" --out bracket_2024.html
```

Same caveat as the World Cup example: not run yet in this environment
(no Python interpreter available -- see the repo README). All data and
JSON specs above are real; run these after installing Python 3.10+.
