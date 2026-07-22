"""League-style play. By default every team faces every other team once
(or twice, home and away). "Winner" is whoever tops the table at the end,
by points. No playoff bracket bolted on here; combine with a bracket
format externally if a league feeds into a postseason.

Real leagues often don't play a clean round robin: the NFL's 17-game
schedule has each team play a fixed, unbalanced set of opponents, not
everyone. Pass an explicit `fixtures` list of (home, away) pairs to
simulate exactly that real schedule instead of the all-pairs default.
"""
from sportelo.formats.base import TournamentFormat


class RoundRobinFormat(TournamentFormat):
    def __init__(self, teams, double_round=True, points=(3, 1, 0), fixtures=None):
        self.teams = list(teams)
        self.double_round = double_round
        self.win_pts, self.draw_pts, self.loss_pts = points
        self.fixtures = [tuple(f) for f in fixtures] if fixtures is not None else None

    def entrants(self):
        return list(self.teams)

    def initial_state(self):
        return {"complete": False}

    def is_complete(self, state):
        return state.get("complete", False)

    def winner(self, state):
        if not self.is_complete(state):
            raise ValueError("season not complete")
        return state["standings"][0]

    def _schedule(self):
        if self.fixtures is not None:
            return self.fixtures
        pairs = []
        n = len(self.teams)
        for i in range(n):
            for j in range(i + 1, n):
                pairs.append((self.teams[i], self.teams[j]))
                if self.double_round:
                    pairs.append((self.teams[j], self.teams[i]))
        return pairs

    def simulate_round(self, state, sim):
        points = {t: 0 for t in self.teams}
        wins = {t: 0 for t in self.teams}
        for home, away in self._schedule():
            self._play(home, away, sim, points, wins)
        # Rank by points, then wins, then a random tiebreak so equal teams
        # don't get a deterministic (alphabetical) edge across simulations.
        standings = sorted(self.teams, key=lambda t: (-points[t], -wins[t], sim.rng.random()))
        return {"complete": True, "standings": standings, "points": points, "wins": wins}

    def _play(self, home, away, sim, points, wins):
        result = sim.result(home, away)
        if result == "A":
            points[home] += self.win_pts
            points[away] += self.loss_pts
            wins[home] += 1
        elif result == "B":
            points[away] += self.win_pts
            points[home] += self.loss_pts
            wins[away] += 1
        else:
            points[home] += self.draw_pts
            points[away] += self.draw_pts

    def progress(self, state):
        if not self.is_complete(state):
            return {}
        return {t: f"position_{i + 1}" for i, t in enumerate(state["standings"])}

    def metrics(self, state):
        if not self.is_complete(state):
            return {}
        return {t: {"wins": state["wins"][t], "points": state["points"][t]} for t in self.teams}
