# Sports Prediction Toolkit — Claude Code Handoff Spec

**Author:** Aneesh Amirineni (`aneesh-a7`)
**Status:** Ready for build
**Timing constraint:** 2026 World Cup is in progress — ship an MVP fast to catch live search/social traffic. Every week of delay is lost distribution.

---

## 1. What this is

Generalize the existing World Cup 2026 prediction engine (Elo rating engine trained on ~49,500 international matches, 50,000-run Monte Carlo simulator, multi-tournament backtest 2006–2022, interactive pick-em HTML tool) into a **reusable, pluggable toolkit** for Elo-based sports prediction — any sport, any league, any tournament format. The World Cup repo becomes the flagship example/demo built on top of the library, not the library itself.

**One-line pitch for the README:** "Drop in a CSV of matches, get an Elo model, a Monte Carlo tournament simulator, a calibration diagram, and an interactive bracket tool — for any sport."

## 2. Why this, why now

- Sports-adjacent repos get real organic traffic during major tournaments — search volume for "world cup predictor," "world cup bracket simulator," "elo rating soccer" spikes hard during the tournament itself.
- The 2026 World Cup is happening *right now* (July 2026). This window closes. Every day this sits unbuilt is lost SEO/social pickup.
- You already have 90% of the hard part done (Elo math, Monte Carlo engine, backtest validation, calibration diagram, auto-refresh pipeline). This is a generalization + packaging exercise, not a from-scratch build.
- Trend alignment: current GitHub virality favors narrow, well-packaged tools that solve one real problem cleanly (see `HKUDS/Vibe-Trading` — 24K stars for a domain-specific prediction/backtesting framework with academic rigor). Sports prediction is the same shape of project, different domain, with a much lower bar to entry (no financial risk/scam-token baggage).

## 3. Non-negotiable fix before anything else

**Fix the "USA" vs. "United States" Elo bug first.** This is a known open item (#followup in the Obsidian vault) where team name mismatches silently reset a team's Elo to the default 1500. Before generalizing anything:

1. Build a canonical team-name normalization layer (alias table: `{"USA": "United States", "USA Men": "United States", ...}`).
2. Add a unit test that asserts every team appearing in the match CSV resolves to exactly one canonical name, and fails loudly (not silently) on an unmapped name.
3. Re-run the backtest after the fix and diff the calibration results against the buggy version — this diff is good content for the README's "lessons learned" section and shows rigor.

This bug is also the perfect proof point for why the toolkit needs a proper data-layer abstraction (see Section 5.2) instead of ad hoc string matching scattered through scripts.

## 4. Scope

### In scope (v1)
- Elo rating engine: configurable K-factor, home-advantage adjustment, margin-of-victory multiplier, decay/regression-to-mean between seasons.
- Match data ingestion: CSV/JSON schema, name normalization layer, pluggable data source adapters.
- Monte Carlo tournament simulator: works for any bracket structure (single elimination, group stage + knockout, round robin) via a declarative tournament format spec.
- Backtesting framework: run the model against historical tournaments, output calibration diagrams (predicted probability vs. actual outcome frequency) and Brier score.
- Interactive HTML pick-em/bracket tool: stdlib-generated, no build step, works for any tournament format spec.
- CLI: `sportelo simulate`, `sportelo backtest`, `sportelo calibrate`, `sportelo build-bracket`.
- Reference implementations: soccer (World Cup, as the flagship demo) + at least one other sport (basketball or an NFL-style single-elim bracket) to prove genericity — this is critical, a "generalized" toolkit that only actually works for soccer isn't generalized.

### Explicitly out of scope (v1)
- Player-level modeling (Elo is team/entity level only).
- Live odds/betting integration (keep it a prediction/education tool, not a gambling tool — also avoids licensing/legal complexity).
- A hosted web service — this stays a local/GitHub-Pages-deployable static tool, matching the "stdlib-only, no infra" ethos of the original project.
- Real-time data feeds — batch ingestion via CSV/API pull, refreshed on a schedule (reuse the existing GitHub Actions auto-refresh pattern).

## 5. Architecture

### 5.1 Package layout
```
sportelo/
├── core/
│   ├── elo.py              # Elo rating engine (pure functions + Team/Match dataclasses)
│   ├── montecarlo.py       # Simulation engine, N-run tournament simulator
│   ├── calibration.py      # Calibration diagram + Brier score computation
│   └── normalize.py        # Team name canonicalization (fixes the USA bug generically)
├── formats/
│   ├── base.py             # Abstract TournamentFormat interface
│   ├── single_elim.py      # Bracket-style knockout
│   ├── group_knockout.py   # Group stage -> knockout (World Cup, Euros)
│   └── round_robin.py      # League-style (Premier League, NBA regular season)
├── adapters/
│   ├── csv_source.py       # Generic CSV ingestion with configurable column mapping
│   └── schema.py           # Canonical Match/Team schema (pydantic or dataclass, stdlib-first)
├── cli.py                  # `sportelo` command entry point
├── viz/
│   └── bracket_html.py     # Generates the interactive pick-em HTML from a tournament spec + Elo output
└── examples/
    ├── world_cup_2026/     # Flagship demo — port the existing project here
    ├── nba_playoffs/       # Second reference implementation (prove genericity)
    └── premier_league/     # Optional third — round robin proves a different format
```

### 5.2 Core abstractions

**`TournamentFormat` (abstract base class)** — this is the key generalization point. Every tournament (World Cup, March Madness, Premier League table) is expressed as:
```python
class TournamentFormat(ABC):
    def entrants(self) -> list[Team]: ...
    def simulate_round(self, standings: dict, elo_ratings: dict) -> dict: ...
    def is_complete(self, state: dict) -> bool: ...
    def winner(self, state: dict) -> Team: ...
```
The Monte Carlo engine only talks to this interface — it never knows whether it's simulating a 32-team knockout or an 82-game NBA season. This is what makes "any sport, any league" true rather than aspirational.

**Name normalization layer** — solves the USA bug generically. A `TeamRegistry` class loads an alias YAML/JSON per sport (`data/aliases/soccer.yaml`, `data/aliases/nba.yaml`) and every ingestion path routes through `registry.canonicalize(name)`. Unmapped names raise, not silently default.

**Elo engine config** — expose K-factor, home advantage, and margin-of-victory multiplier as parameters (not hardcoded), since different sports need different tuning (soccer typically K=20-40, NBA needs a much higher K due to game frequency and margin-of-victory effects).

### 5.3 Data flow
```
raw match CSV → adapter (normalize + validate) → Elo engine (rolling ratings) →
  ├── backtest.py → calibration diagram + Brier score (validates the model)
  └── montecarlo.py → N simulations of a TournamentFormat → win probabilities →
        └── bracket_html.py → interactive pick-em tool
```

## 6. CLI design (sketch)

```bash
# Fit Elo ratings from historical match data
sportelo fit --data data/matches.csv --sport soccer --k-factor 32 --out ratings.json

# Backtest against a known historical tournament, output calibration diagram
sportelo backtest --ratings ratings.json --tournament data/tournaments/wc2022.yaml --out backtest_report.html

# Run Monte Carlo simulation for an upcoming tournament
sportelo simulate --ratings ratings.json --format group_knockout --bracket data/tournaments/wc2026.yaml --runs 50000 --out sim_results.json

# Generate the interactive pick-em HTML
sportelo build-bracket --sim sim_results.json --out public/index.html
```

Each subcommand should also be usable as a library import (`from sportelo.core import EloEngine`) — CLI is a thin wrapper, not the only interface. This matters for anyone who wants to embed the toolkit rather than shell out to it.

## 7. Migration plan from the existing World Cup repo

1. **Extract, don't rewrite.** Pull the existing Elo math and Monte Carlo loop out of the World Cup scripts nearly as-is — the logic is already validated by the 2006–2022 backtest. Wrap it behind the new interfaces rather than reimplementing.
2. **Fix the name bug during extraction** (Section 3) — this is the natural point to do it since you're already touching the ingestion code.
3. **Build `single_elim` and `group_knockout` formats first** (World Cup needs `group_knockout`). Port the existing World Cup logic into `examples/world_cup_2026/` using the new library, confirm outputs match the pre-refactor version bit-for-bit (minus the name-bug fix) as a regression check.
4. **Build one non-soccer reference implementation** before calling this "generalized" — NBA playoffs (`single_elim`, best-of-7 series instead of single game, which is a good test of the format abstraction's flexibility) is a strong second example because NBA playoff bracket predictors are also search-friendly content, just on a different calendar (spreads out your traffic across the year instead of a single World Cup spike).
5. **Keep the GitHub Actions auto-refresh pattern**, generalized to refresh whichever example tournaments are currently live.

## 8. Validation / credibility

Carry over the rigor that made the original project strong, generalized:

- Multi-tournament backtest (2006–2022 already done for soccer) — do a lighter version for the second sport (a few recent seasons is enough to prove the format works, doesn't need to match soccer's depth).
- Calibration diagram (predicted probability bucket vs. actual outcome frequency) — this is the single most credibility-building visual in the repo. Lead the README with it.
- Brier score reported next to a naive baseline (e.g., "coin flip" or "always favor higher-seed") so readers can see the model is actually adding value, not just producing plausible-looking numbers.

## 9. README strategy (this is what drives stars)

- Open with the calibration diagram image, not text.
- One-paragraph pitch, then a 30-second GIF/animated screenshot of the pick-em bracket tool.
- "Works for any Elo-rateable sport" claim immediately backed by showing two different sports side by side (soccer + NBA), not just asserted.
- Quickstart: `pip install -e .` (or equivalent) → 3 commands → working bracket, under 2 minutes.
- A short "How this differs from other sports prediction repos" section — most public sports Elo projects are single-sport, single-file scripts; the format abstraction + multi-sport backtest is the actual differentiator, say so explicitly.
- Link the World Cup live demo prominently — a working, current, real-tournament demo is worth more than any amount of description.

## 10. Distribution / timing plan

- Ship the World Cup flagship demo update **immediately** (even before the full generalization is done) if the current repo has any stale/buggy output — a working, correct, live-tournament tool matters more than architectural purity right now.
- Post to r/soccer, r/MachineLearning, Hacker News ("Show HN: I built an Elo + Monte Carlo bracket simulator, backtested against 2006–2022 World Cups") timed to a marquee World Cup match (semifinal/final) for maximum relevance.
- Cross-post the NBA reference implementation later, timed to the actual NBA season/playoffs — this gives you a second traffic wave instead of one spike that dies after the World Cup ends.
- Reuse your existing GitHub handle/profile README to link this prominently alongside `dispatch`.

## 11. Stretch goals (post-v1, don't block launch on these)

- Elo decay/season-carryover for multi-season sports (NBA, Premier League).
- Ratings export as a small static JSON API consumable by other projects (feeds the "infra other people build on" flywheel).
- A `sportelo compare` command to A/B test different K-factor/home-advantage configs against the backtest, visualized.
- Community-contributed `formats/` and `examples/` (cricket, tennis draws, F1 championship points) — structure the repo so this is an easy PR, not a maintainer bottleneck.

## 12. Repo meta

- **Name suggestion:** `sportelo` (short, greppable, not soccer-specific — avoids boxing yourself into "just a World Cup tool").
- **License:** MIT (matches the ecosystem norm for this class of tool — `superpowers`, `strix`, etc. are all permissive).
- **Language:** Python, stdlib-first where possible (matches your existing World Cup project's constraint and keeps the "no dependency hell" pitch intact); numpy is a reasonable exception for the Monte Carlo loop if it meaningfully speeds up 50K-run simulations.
- Tag the repo topics: `sports-analytics`, `elo-rating`, `monte-carlo-simulation`, `world-cup-2026`, `sports-prediction` — topic tags are a real discovery channel on GitHub.

## 13. Definition of done for v1 launch

- [ ] USA/United States bug fixed and regression-tested.
- [ ] `TournamentFormat` abstraction implemented with `group_knockout` and `single_elim`.
- [ ] World Cup example ported and matches pre-refactor output (minus the bug fix).
- [ ] One additional sport reference implementation working end-to-end.
- [ ] Backtest + calibration diagram generated for both examples.
- [ ] CLI functional for all four subcommands.
- [ ] README with calibration image, GIF, quickstart, and the "how this differs" section.
- [ ] Repo public, topics tagged, pinned on your profile.
