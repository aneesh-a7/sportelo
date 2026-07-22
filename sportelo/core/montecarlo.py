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

from sportelo.core.elo import EloEngine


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

    def win_prob(self, a, b):
        return self.engine.expected(a, b, neutral=self.neutral)

    def result(self, a, b):
        """Return 'A', 'B', or 'D' (draw) for a single match between a
        and b."""
        p_a = self.win_prob(a, b)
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

    def winner(self, a, b):
        """Return the winning team of a decisive (no-draw) match."""
        return a if self.rng.random() < self.win_prob(a, b) else b


@dataclass
class SimulationResult:
    runs: int
    champion_counts: Counter
    stage_counts: dict  # team -> {stage_label: count}

    def win_prob(self, team):
        return self.champion_counts.get(team, 0) / self.runs

    def stage_prob(self, team, stage):
        return self.stage_counts.get(team, {}).get(stage, 0) / self.runs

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


def simulate(format_, ratings, *, runs=10_000, seed=None, neutral=True, draw_model=None):
    """Run `format_` forward `runs` times from a snapshot of `ratings`
    (team -> Elo rating, e.g. from EloEngine.snapshot()).

    A fresh EloEngine is seeded from `ratings` for each call so the
    simulation never mutates the ratings the caller fit on real data.
    """
    rng = random.Random(seed)
    champion_counts = Counter()
    stage_counts = defaultdict(Counter)

    for _ in range(runs):
        engine = EloEngine()
        for team, rating in ratings.items():
            engine.ratings[team] = rating
        sim = MatchSimulator(engine=engine, rng=rng, neutral=neutral, draw_model=draw_model)

        state = format_.initial_state()
        while not format_.is_complete(state):
            state = format_.simulate_round(state, sim)

        champion_counts[format_.winner(state)] += 1
        for team, label in format_.progress(state).items():
            stage_counts[team][label] += 1

    return SimulationResult(runs=runs, champion_counts=champion_counts, stage_counts=dict(stage_counts))
