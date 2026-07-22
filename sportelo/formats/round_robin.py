"""League-style play: every team faces every other team once (or twice,
home and away). "Winner" is whoever tops the table at the end, by points.
No playoff bracket bolted on here; combine with SingleElimFormat
externally if a league feeds into a postseason.
"""
from sportelo.formats.base import TournamentFormat


class RoundRobinFormat(TournamentFormat):
    def __init__(self, teams, double_round=True, points=(3, 1, 0)):
        self.teams = list(teams)
        self.double_round = double_round
        self.win_pts, self.draw_pts, self.loss_pts = points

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

    def simulate_round(self, state, sim):
        points = {t: 0 for t in self.teams}
        n = len(self.teams)
        for i in range(n):
            for j in range(i + 1, n):
                a, b = self.teams[i], self.teams[j]
                self._play(a, b, sim, points)
                if self.double_round:
                    self._play(b, a, sim, points)
        standings = sorted(self.teams, key=lambda t: (-points[t], sim.rng.random()))
        return {"complete": True, "standings": standings, "points": points}

    def _play(self, home, away, sim, points):
        result = sim.result(home, away)
        if result == "A":
            points[home] += self.win_pts
            points[away] += self.loss_pts
        elif result == "B":
            points[away] += self.win_pts
            points[home] += self.loss_pts
        else:
            points[home] += self.draw_pts
            points[away] += self.draw_pts

    def progress(self, state):
        if not self.is_complete(state):
            return {}
        return {t: f"position_{i + 1}" for i, t in enumerate(state["standings"])}
