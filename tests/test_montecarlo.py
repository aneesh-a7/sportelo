import pytest

from sportelo.core.montecarlo import MatchSimulator, simulate
from sportelo.core.elo import EloEngine
from sportelo.formats.single_elim import SingleElimFormat


def test_simulate_favors_higher_rated_team():
    fmt = SingleElimFormat(["Strong", "Weak"], round_labels=["final"])
    ratings = {"Strong": 1800, "Weak": 1400}
    result = simulate(fmt, ratings, runs=2000, seed=7)

    assert result.runs == 2000
    assert result.win_prob("Strong") > result.win_prob("Weak")
    assert result.win_prob("Strong") + result.win_prob("Weak") == pytest.approx(1.0)


def test_simulate_is_reproducible_with_same_seed():
    fmt = SingleElimFormat(["A", "B", "C", "D"], round_labels=["semifinal", "final"])
    ratings = {"A": 1600, "B": 1550, "C": 1500, "D": 1450}
    r1 = simulate(fmt, ratings, runs=500, seed=42)
    r2 = simulate(fmt, ratings, runs=500, seed=42)
    assert r1.champion_counts == r2.champion_counts


def test_simulate_does_not_mutate_input_ratings():
    fmt = SingleElimFormat(["A", "B"], round_labels=["final"])
    ratings = {"A": 1600, "B": 1400}
    frozen = dict(ratings)
    simulate(fmt, ratings, runs=100, seed=1)
    assert ratings == frozen


def test_every_run_assigns_exactly_one_terminal_stage_per_team():
    # A 4-team bracket eliminates every team in exactly one of: lost in the
    # semifinal, lost in the final, or won it (champion) -- mutually
    # exclusive and exhaustive, so each team's stage counts must sum to
    # the total number of runs.
    fmt = SingleElimFormat(["A", "B", "C", "D"], round_labels=["semifinal", "final"])
    ratings = {"A": 1700, "B": 1500, "C": 1500, "D": 1500}
    result = simulate(fmt, ratings, runs=1000, seed=3)
    for team in ("A", "B", "C", "D"):
        assert sum(result.stage_counts[team].values()) == result.runs


def test_match_simulator_win_prob_matches_engine_expectation():
    engine = EloEngine()
    engine.ratings["A"] = 1600
    engine.ratings["B"] = 1400
    import random
    sim = MatchSimulator(engine=engine, rng=random.Random(0), neutral=True)
    assert sim.win_prob("A", "B") == engine.expected("A", "B", neutral=True)
