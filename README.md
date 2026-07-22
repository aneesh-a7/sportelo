# sportelo

Drop in a CSV of matches, get an Elo model, a Monte Carlo tournament
simulator, a calibration diagram, and an interactive bracket tool — for
any sport.

> Calibration diagram goes here once you run the quickstart below
> (`sportelo backtest ... --out backtest_report.html`). Not committed as a
> static image because it's generated from real data by the tool itself,
> not hand-drawn for the README.

This started as a single-purpose World Cup 2026 prediction site
([live demo](https://aneesh-a7.github.io/wc2026-elo/)). Pulling the Elo
engine and Monte Carlo simulator out from under that project and
generalizing them is what this repo is. The World Cup is now the flagship
*example* built on the library, not the library itself — see
[`examples/nba_playoffs`](examples/nba_playoffs) for the same code
predicting a completely different sport.

## Three sports, one library

|                    | [World Cup 2026](examples/world_cup_2026) | [NBA Playoffs](examples/nba_playoffs) | [NFL](examples/nfl) |
|--------------------|--------------------------------------------|----------------------------------------|----------------------|
| Format             | `group_knockout` (12 groups, top 2 + 8 best thirds) | `single_elim`, best-of-7 series | `round_robin` (real schedule) + `conference_playoff` (byes, reseeding) |
| Training data      | 49,521 matches, 1872–2026 | 90 playoff series, 2019–2024 | 7,276 games, 1999–2025 |
| Draws?             | Yes (empirical draw model) | No | Rare (0.2%, modeled) |
| Home advantage     | Neutral tournament | Higher seed hosts | 48 Elo pts, home + higher seed |
| Backtest           | 2006–2022 World Cups, no-leakage | 2020–2024 postseasons, no-leakage | 2020–2025 seasons, no-leakage |
| Name-mismatch bugs caught | 2 (`USA`/`United States`, `Bosnia & Herzegovina`/`Bosnia and Herzegovina`) | 0 found (small, clean dataset) | 3 relocated franchises (`SD`→`LAC`, `OAK`→`LV`, `STL`→`LA`) |

No example has any sport-specific code outside its own `examples/`
directory. `sportelo/core`, `sportelo/formats`, `sportelo/adapters`, and
`sportelo/viz` don't know soccer from basketball from football. The NFL
example projects both regular-season win totals (off the real, unbalanced
schedule) and a full playoff run (7 seeds per conference, first-round
byes, reseeding, neutral-site final).

## Quickstart

```bash
pip install -e .
cd examples/world_cup_2026
sportelo fit --data data/intl_results.csv --columns-file data/columns.json \
  --aliases ../../data/aliases/soccer.json --home-advantage 100 \
  --mov soccer --k-fallback soccer --k-overrides-file data/k_overrides.json \
  --out ratings.json
sportelo build-bracket --ratings ratings.json --seeds data/round_of_16_seeds.json \
  --round-labels data/round_of_16_labels.json --title "World Cup 2026" --out bracket.html
```

That's a working, clickable pick-em bracket from 49,521 real matches in
three commands. Full walkthroughs (fit, backtest, simulate, build-bracket)
for both examples are in their READMEs.

## Showcase site

[`site/`](site) is a four-page static dashboard — a landing page plus one
per sport — built on top of the real, already-generated CLI output. No
number on it is hand-typed; `site/build_site.py` reads the same JSON
artifacts the examples produce. See [`site/README.md`](site/README.md) to
regenerate it.

## How this differs from other sports prediction repos

Most public Elo-for-sports projects are a single script, hardcoded to one
sport's data shape, with the rating math, the bracket logic, and the data
loading all tangled together. Generalizing that here meant pulling out a
real abstraction — `TournamentFormat` — that the Monte Carlo engine talks
to instead of the sport's own bracket code. Swapping `group_knockout` for
`single_elim` for `round_robin` doesn't touch the simulator, the
calibration scoring, or the CLI at all. The soccer/NBA comparison above is
the proof: same library, two sports, verified structurally against the
real 2024 NBA bracket and the real 2026 World Cup group draw.

The other differentiator is what gets measured. The headline number isn't
accuracy — picking the higher-rated side correctly is easy and mostly
just reflects that the higher-rated side is usually better. Every backtest
here reports Brier score against two baselines (always-pick-the-favorite,
coin-flip) and a calibration curve, so "the model says 70%" can actually
be checked against how often that side won.

## Architecture

```
sportelo/
├── core/
│   ├── elo.py          # Elo engine: configurable K, home advantage, MOV, decay
│   ├── montecarlo.py   # sport-agnostic N-run tournament simulator
│   ├── backtest.py      # no-leakage chronological backtesting
│   ├── calibration.py   # Brier score, log-loss, calibration curve, baselines
│   └── normalize.py     # team name canonicalization (the USA/United States fix, generalized)
├── formats/
│   ├── base.py               # TournamentFormat interface
│   ├── single_elim.py        # fixed-slot bracket knockout (NCAA, power-of-two draws)
│   ├── group_knockout.py     # group stage -> knockout, with wildcard slots (World Cup, Euros)
│   ├── round_robin.py        # league table, all-pairs or a real fixture list (NFL, Premier League)
│   ├── seeded_bracket.py     # reseeding knockout with byes (higher seed plays lowest survivor)
│   └── conference_playoff.py # two seeded brackets -> neutral-site final (NFL playoffs)
├── adapters/
│   ├── schema.py         # canonical Match dataclass
│   └── csv_source.py     # generic CSV ingestion, configurable columns
├── viz/
│   ├── bracket_html.py       # interactive pick-em bracket, stdlib-generated, no build step
│   └── calibration_chart.py  # calibration diagram as inline SVG
├── cli.py               # sportelo fit / backtest / simulate / build-bracket
data/aliases/             # per-sport team name alias tables (soccer.json, nba.json)
examples/
├── world_cup_2026/       # flagship: real data, group_knockout, draws
└── nba_playoffs/         # second sport: single_elim, best-of-7, no draws
```

Every CLI subcommand is a thin wrapper over a library call — `sportelo fit`
calls `sportelo.core.elo.fit()`, `sportelo simulate` calls
`sportelo.core.montecarlo.simulate()`. Nothing meaningful lives only in
argparse glue; `from sportelo.core import EloEngine` gets you the same
thing the CLI does.

## Design decisions

- **Zero required dependencies.** Pure standard library — `argparse`,
  `csv`, `json`, `dataclasses`, `random`. Team-name aliases are JSON, not
  YAML, so nothing outside the base install is needed to run any of it.
  `numpy` is an optional extra (`pip install -e .[fast]`) if a 50k-run
  Monte Carlo needs to go faster; nothing in the core requires it.
- **The `TournamentFormat` abstraction is the actual generalization
  point**, not a decorative interface. The Monte Carlo engine never
  branches on sport or format — see `sportelo/core/montecarlo.py`.
- **Team name canonicalization raises loudly, never silently.** A
  registry that doesn't recognize a name is a bug in the alias table, and
  finding out about it at load time (not as a silently-wrong rating three
  months later) is the entire point of `TeamRegistry`.
- **No official-draw-rules fidelity for `group_knockout`.** Replicating
  FIFA's actual crossed-group seeding pots is out of scope; the default
  seeding crosses the top half of the advancing field against the bottom
  half. Pass a custom `seed_knockout` if a competition needs its real
  draw rules.

## What's not here

- Player-level modeling (Elo is team/entity level only).
- Live odds or betting integration.
- A hosted web service — this is a local/GitHub-Pages-deployable tool,
  same as the World Cup project it came from.
- Real-time data feeds — batch CSV/JSON ingestion, refreshed on whatever
  schedule the data source needs.

See [`HANDOFF.md`](HANDOFF.md) for the original build spec, including
stretch goals (Elo decay across seasons, a `sportelo compare` command for
A/B testing K-factor configs, community-contributed formats).

## License

MIT.
