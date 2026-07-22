import random

import pytest


class DummySim:
    """Deterministic stand-in for MatchSimulator: the alphabetically first
    team always wins. Lets format logic be tested without going through
    real Elo ratings or randomness.
    """

    def __init__(self):
        self.rng = random.Random(0)

    def winner(self, a, b, neutral=None):
        return min(a, b)

    def result(self, a, b, neutral=None):
        return "A" if self.winner(a, b) == a else "B"

    def win_prob(self, a, b, neutral=None):
        return 1.0 if self.winner(a, b) == a else 0.0


@pytest.fixture
def dummy_sim():
    return DummySim()
