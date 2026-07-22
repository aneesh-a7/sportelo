"""Sport-agnostic Elo rating engine.

Core formula is the standard Elo update (as used by eloratings.net for
football): R_new = R_old + K * (actual - expected), with K optionally
scaled by match importance and margin of victory, and an optional home
advantage applied only for non-neutral-venue matches. Everything else in
this module is exposing those knobs as config instead of hardcoding them,
since a K that's right for soccer (infrequent, low-scoring) is wrong for
basketball (frequent, high-scoring, blowout-prone).
"""
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Callable, Optional


def expected(rating_a, rating_b):
    """Standard Elo win expectation for A over B, divisor 400."""
    return 1.0 / (1.0 + 10 ** ((rating_b - rating_a) / 400.0))


@dataclass
class EloConfig:
    base_rating: float = 1500.0
    k_factor: float = 32.0
    home_advantage: float = 0.0
    # Optional multiplier applied to K based on margin of victory (goal
    # difference, point spread, etc). Signature: margin -> multiplier.
    mov_multiplier: Optional[Callable[[float], float]] = None
    # Per-category K override (e.g. a World Cup match matters more than a
    # friendly). Falls back to k_factor when the category isn't listed.
    k_overrides: dict = field(default_factory=dict)
    # Optional catch-all for categories not in k_overrides, e.g. matching
    # substrings like "qualification" or "friendly" across hundreds of
    # differently-named competitions instead of listing every one exactly.
    # Signature: category -> K. Only consulted when category is not None
    # and not an exact key in k_overrides.
    k_fallback: Optional[Callable[[str], float]] = None

    def k_for(self, category=None):
        if category is not None and category in self.k_overrides:
            return self.k_overrides[category]
        if category is not None and self.k_fallback is not None:
            return self.k_fallback(category)
        return self.k_factor


class EloEngine:
    def __init__(self, config=None):
        self.config = config or EloConfig()
        self.ratings = defaultdict(lambda: self.config.base_rating)
        self.matches_played = defaultdict(int)

    def rating(self, team):
        return self.ratings[team]

    def expected(self, team_a, team_b, neutral=True):
        """Win expectation for team_a, applying home advantage if `team_a`
        is the home side of a non-neutral-venue match."""
        ha = 0.0 if neutral else self.config.home_advantage
        return expected(self.ratings[team_a] + ha, self.ratings[team_b])

    def update(self, home, away, home_score, away_score, *, category=None, neutral=True):
        """Apply one match result and return (rating_delta, pre-match win
        expectation for the home side)."""
        margin = abs(home_score - away_score)
        if home_score > away_score:
            outcome = 1.0
        elif home_score < away_score:
            outcome = 0.0
        else:
            outcome = 0.5

        ha = 0.0 if neutral else self.config.home_advantage
        we = expected(self.ratings[home] + ha, self.ratings[away])

        k = self.config.k_for(category)
        if self.config.mov_multiplier is not None:
            k *= self.config.mov_multiplier(margin)

        delta = k * (outcome - we)
        self.ratings[home] += delta
        self.ratings[away] -= delta
        self.matches_played[home] += 1
        self.matches_played[away] += 1
        return delta, we

    def snapshot(self):
        """Return a plain dict copy of current ratings (safe to freeze)."""
        return dict(self.ratings)

    def regress_to_mean(self, weight):
        """Pull every rating toward base_rating by `weight` (0..1).

        Call between seasons for sports where roster turnover means last
        year's rating shouldn't carry forward at full strength.
        """
        if not 0.0 <= weight <= 1.0:
            raise ValueError("weight must be between 0 and 1")
        base = self.config.base_rating
        for team in list(self.ratings):
            self.ratings[team] = (1 - weight) * self.ratings[team] + weight * base


def fit(matches, config=None):
    """Build an EloEngine by replaying `matches` in chronological order.
    Matches must sort correctly by their `date` string (ISO-formatted
    dates do); ties in date keep CSV row order.
    """
    engine = EloEngine(config)
    for m in sorted(matches, key=lambda m: m.date):
        engine.update(m.home, m.away, m.home_score, m.away_score, category=m.category or None, neutral=m.neutral)
    return engine


def margin_of_victory_multiplier(thresholds):
    """Build a step-function MOV multiplier from a sorted list of
    (margin_at_least, multiplier) pairs, e.g. the eloratings.net soccer
    curve: [(0, 1.0), (2, 1.5), (3, 1.75)], with a linear extension past
    the last breakpoint (+1/8 per additional goal), matching the reference
    implementation this was extracted from.
    """
    thresholds = sorted(thresholds, key=lambda t: t[0])

    def mov(margin):
        result = thresholds[0][1]
        for at_least, mult in thresholds:
            if margin >= at_least:
                result = mult
            else:
                break
        last_margin, last_mult = thresholds[-1]
        if margin > last_margin:
            result = last_mult + (margin - last_margin) / 8.0
        return result

    return mov
