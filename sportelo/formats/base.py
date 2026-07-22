"""The TournamentFormat interface.

This is the generalization point of the whole toolkit: the Monte Carlo
engine (`sportelo.core.montecarlo`) only ever talks to a format through
this interface. It doesn't know or care whether it's simulating a 32-team
knockout, a 48-team group-and-knockout World Cup, or an 82-game league
season. Every concrete format in this package (single elimination, group
stage + knockout, round robin) is just a different way of turning
"a match simulator" plus "a starting field" into a champion.
"""
from abc import ABC, abstractmethod


class TournamentFormat(ABC):
    @abstractmethod
    def entrants(self):
        """Return the list of team names that start the tournament."""

    @abstractmethod
    def initial_state(self):
        """Return the state dict a fresh simulation run starts from."""

    @abstractmethod
    def simulate_round(self, state, sim):
        """Advance `state` by one step (a round, a group matchday, a
        playoff series) using `sim` (a MatchSimulator) to resolve
        individual matches. Returns the new state; must not mutate the
        passed-in state, since Monte Carlo runs share the format instance
        across simulations."""

    @abstractmethod
    def is_complete(self, state):
        """True once `state` represents a finished tournament."""

    @abstractmethod
    def winner(self, state):
        """Return the champion. Only valid once is_complete(state)."""

    def progress(self, state):
        """Return {team: label} describing how far each team got, for
        stats like 'reached the semifinal' or 'won the group'. Default
        implementation only reports the champion; formats with meaningful
        intermediate stages should override this."""
        if self.is_complete(state):
            return {self.winner(state): "champion"}
        return {}

    def metrics(self, state):
        """Return {team: {metric_name: numeric_value}} for a finished run,
        e.g. {team: {"wins": 11}}. The Monte Carlo engine averages these
        across all runs, giving projections like expected win totals. The
        default reports nothing; formats with a meaningful per-team number
        (a league's win/point totals) should override this."""
        return {}
