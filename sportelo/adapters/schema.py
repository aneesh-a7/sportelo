"""Canonical match schema every adapter converges on. Downstream code
(the Elo engine, the backtester, the CLI) only ever sees `Match` objects,
never a raw CSV row or API response shape, so adding a new data source
means writing one adapter, not touching every consumer.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Match:
    date: str  # ISO-ish, sortable as a plain string (YYYY-MM-DD)
    home: str
    away: str
    home_score: float
    away_score: float
    category: str = ""  # competition/tournament/round; feeds K-factor overrides
    neutral: bool = False
    season: str = ""

    @property
    def margin(self):
        return abs(self.home_score - self.away_score)

    @property
    def outcome(self):
        if self.home_score > self.away_score:
            return "H"
        if self.home_score < self.away_score:
            return "A"
        return "D"
