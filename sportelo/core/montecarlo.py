"""Generic Monte Carlo tournament simulator.

Runs a TournamentFormat forward N times from a fixed set of Elo ratings
and tallies how often each team reaches each stage. The engine never
looks at what kind of tournament it's running; all of that lives in the
format. This is what makes "any sport, any bracket" true rather than
aspirational: swap the format, keep the engine.
"""
import random
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Callable, Optional

from sportelo.core.elo import EloConfig, EloEngine


@dataclass
class MatchSimulator:
    """Resolves a single hypothetical match between two teams using
    current Elo ratings. Formats call this; they never touch the Elo
    engine or `random` directly, which is what keeps simulations
    reproducible from a single seed.
    """

    engine: EloEngine
    rng: random.Random
    neutral: bool = True
    # Win-prob -> draw-prob. None means the sport has no draws (basketball,
    # single-elim knockouts). Supplying one lets group/league stages model
    # draws (soccer table play) realistically.
    draw_model: Optional[Callable[[float], float]] = None

    def win_prob(self, a, b, neutral=None):
        """P(a beats b). `a` is treated as the home side; home advantage
        applies unless the match is neutral-site. `neutral=None` uses the
        simulator's default; pass True/False to override for one match
        (e.g. a neutral-site final in an otherwise home-hosted bracket)."""
        is_neutral = self.neutral if neutral is None else neutral
        return self.engine.expected(a, b, neutral=is_neutral)

    def result(self, a, b, neutral=None):
        """Return 'A', 'B', or 'D' (draw) for a single match between a
        and b."""
        p_a = self.win_prob(a, b, neutral=neutral)
        if self.draw_model is not None:
            draw = self.draw_model(p_a)
            draw = min(max(draw, 0.0), 1.0)
            p_a_outright = p_a * (1 - draw)
            r = self.rng.random()
            if r < p_a_outright:
                return "A"
            if r < p_a_outright + draw:
                return "D"
            return "B"
        return "A" if self.rng.random() < p_a else "B"

    def winner(self, a, b, neutral=None):
        """Return the winning team of a decisive (no-draw) match."""
        return a if self.rng.random() < self.win_prob(a, b, neutral=neutral) else b


@dataclass
class SimulationResult:
    runs: int
    champion_counts: Counter
    stage_counts: dict  # team -> {stage_label: count}
    metric_sums: dict = None  # team -> {metric_name: summed value across runs}

    def win_prob(self, team):
        return self.champion_counts.get(team, 0) / self.runs

    def stage_prob(self, team, stage):
        return self.stage_counts.get(team, {}).get(stage, 0) / self.runs

    def metric_average(self, team, metric):
        if not self.metric_sums:
            return None
        return self.metric_sums.get(team, {}).get(metric, 0) / self.runs

    def metric_averages(self):
        """Return {team: {metric_name: average}} across all runs, or {} if
        the format exposed no metrics."""
        if not self.metric_sums:
            return {}
        return {
            team: {name: total / self.runs for name, total in metrics.items()}
            for team, metrics in self.metric_sums.items()
        }

    def summary(self, teams=None):
        """Return {team: {stage_label: probability}} for every stage each
        team reached in at least one simulation, sorted by title odds."""
        teams = teams or sorted(
            self.stage_counts, key=lambda t: -self.champion_counts.get(t, 0)
        )
        return {
            t: {
                label: count / self.runs
                for label, count in self.stage_counts.get(t, {}).items()
            }
            for t in teams
        }


def simulate(format_, ratings, *, runs=10_000, seed=None, neutral=True,
             draw_model=None, home_advantage=0.0):
    """Run `format_` forward `runs` times from a snapshot of `ratings`
    (team -> Elo rating, e.g. from EloEngine.snapshot()).

    A fresh EloEngine is seeded from `ratings` for each call so the
    simulation never mutates the ratings the caller fit on real data.
    `home_advantage` is the Elo bump applied to the first team of any
    non-neutral match (only meaningful when `neutral=False`, e.g. a real
    home-and-away league schedule); it must match the value used at fit
    time for the odds to be consistent.
    """
    rng = random.Random(seed)
    config = EloConfig(home_advantage=home_advantage)
    champion_counts = Counter()
    stage_counts = defaultdict(Counter)
    metric_sums = defaultdict(Counter)

    for _ in range(runs):
        engine = EloEngine(config)
        for team, rating in ratings.items():
            engine.ratings[team] = rating
        sim = MatchSimulator(engine=engine, rng=rng, neutral=neutral, draw_model=draw_model)

        state = format_.initial_state()
        while not format_.is_complete(state):
            state = format_.simulate_round(state, sim)

        champion_counts[format_.winner(state)] += 1
        for team, label in format_.progress(state).items():
            stage_counts[team][label] += 1
        for team, metrics in format_.metrics(state).items():
            for name, value in metrics.items():
                metric_sums[team][name] += value

    return SimulationResult(
        runs=runs,
        champion_counts=champion_counts,
        stage_counts=dict(stage_counts),
        metric_sums={t: dict(m) for t, m in metric_sums.items()} or None,
    )
