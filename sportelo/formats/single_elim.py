"""Bracket-style knockout: NCAA tournament, NBA/NFL playoffs, a World Cup
round of 16. Entrants are supplied pre-seeded (index 0 plays index 1,
index 2 plays index 3, ...); building that seed order is the caller's job,
so this format stays agnostic to how seeding is decided.
"""
from sportelo.formats.base import TournamentFormat


class SingleElimFormat(TournamentFormat):
    def __init__(self, seeds, best_of=1, round_labels=None):
        seeds = list(seeds)
        if len(seeds) < 2 or (len(seeds) & (len(seeds) - 1)) != 0:
            raise ValueError("single elimination needs a power-of-two number of seeds")
        self.seeds = seeds
        self.best_of = best_of
        n_rounds = len(seeds).bit_length() - 1
        self.round_labels = list(round_labels) if round_labels else [
            f"round_{i + 1}" for i in range(n_rounds)
        ]
        if len(self.round_labels) != n_rounds:
            raise ValueError(f"expected {n_rounds} round labels for {len(seeds)} seeds, got {len(self.round_labels)}")

    def entrants(self):
        return list(self.seeds)

    def initial_state(self):
        return {"field": list(self.seeds), "round_index": 0, "reached": {}}

    def is_complete(self, state):
        return len(state["field"]) == 1

    def winner(self, state):
        if not self.is_complete(state):
            raise ValueError("tournament not complete")
        return state["field"][0]

    def simulate_round(self, state, sim):
        field = state["field"]
        label = self.round_labels[state["round_index"]]
        reached = dict(state["reached"])
        for t in field:
            reached[t] = label

        next_field = []
        for i in range(0, len(field), 2):
            next_field.append(self._play_series(field[i], field[i + 1], sim))

        return {"field": next_field, "round_index": state["round_index"] + 1, "reached": reached}

    def _play_series(self, a, b, sim):
        if self.best_of == 1:
            return sim.winner(a, b)
        wins_needed = self.best_of // 2 + 1
        wins = {a: 0, b: 0}
        while wins[a] < wins_needed and wins[b] < wins_needed:
            wins[sim.winner(a, b)] += 1
        return a if wins[a] > wins[b] else b

    def progress(self, state):
        result = dict(state["reached"])
        if self.is_complete(state):
            result[state["field"][0]] = "champion"
        return result
