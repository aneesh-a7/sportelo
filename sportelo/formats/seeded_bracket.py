"""Reseeding knockout with byes: the NFL playoff shape.

Two things make this different from SingleElimFormat and worth its own
format:

1. Byes. A 7-team field isn't a power of two. The top seed sits out the
   first round while the other six play, then rejoins. SingleElimFormat
   requires a power-of-two field and fixed slot pairings, so it can't
   express this.
2. Reseeding. After each round the NFL re-pairs the survivors by seed:
   the highest remaining seed always plays the lowest remaining seed.
   That's not a fixed bracket -- who you face next depends on which other
   seeds survived, which a slot bracket can't represent.

Entrants are supplied already ranked best-to-worst (seed 1 first). The
number that get a first-round bye is `byes`.
"""
from sportelo.formats.base import TournamentFormat


class SeededBracketFormat(TournamentFormat):
    def __init__(self, seeds, byes=0, best_of=1, round_labels=None):
        seeds = list(seeds)
        n = len(seeds)
        if n < 2:
            raise ValueError("need at least two seeds")
        playing_first_round = n - byes
        if byes < 0 or playing_first_round < 0:
            raise ValueError("byes must be between 0 and the number of seeds")
        if playing_first_round % 2 != 0:
            raise ValueError(
                f"{playing_first_round} teams playing the first round is odd; "
                f"adjust byes so an even number play each round"
            )
        # After byes rejoin, the surviving field must collapse cleanly by
        # halving each round: (n - byes) / 2 winners + byes must be a power
        # of two.
        after_first = playing_first_round // 2 + byes
        if after_first < 1 or (after_first & (after_first - 1)) != 0:
            raise ValueError(
                f"field doesn't reduce to a power of two after the first round "
                f"(got {after_first}); check seeds/byes"
            )

        self.seeds = seeds
        self.byes = byes
        self.best_of = best_of
        self.seed_of = {team: i for i, team in enumerate(seeds)}

        n_rounds = 1 + (after_first.bit_length() - 1)
        self.round_labels = list(round_labels) if round_labels else [
            f"round_{i + 1}" for i in range(n_rounds)
        ]
        if len(self.round_labels) != n_rounds:
            raise ValueError(f"expected {n_rounds} round labels, got {len(self.round_labels)}")

    def entrants(self):
        return list(self.seeds)

    def initial_state(self):
        return {"alive": list(self.seeds), "round_index": 0, "reached": {}, "first_round_done": False}

    def is_complete(self, state):
        return len(state["alive"]) == 1

    def winner(self, state):
        if not self.is_complete(state):
            raise ValueError("bracket not complete")
        return state["alive"][0]

    def _rank(self, team):
        return self.seed_of[team]

    def simulate_round(self, state, sim):
        alive = state["alive"]
        label = self.round_labels[state["round_index"]]
        reached = dict(state["reached"])
        for t in alive:
            reached.setdefault(t, label)
            reached[t] = label

        # Best-to-worst by seed so the top seed plays the weakest survivor.
        ranked = sorted(alive, key=self._rank)
        if not state["first_round_done"] and self.byes:
            bye_teams = ranked[: self.byes]
            playing = ranked[self.byes:]
        else:
            bye_teams = []
            playing = ranked

        # Reseed: 1 vs lowest, 2 vs next-lowest, ...
        winners = []
        i, j = 0, len(playing) - 1
        while i < j:
            winners.append(self._play_series(playing[i], playing[j], sim))
            i += 1
            j -= 1

        next_alive = bye_teams + winners
        return {
            "alive": next_alive,
            "round_index": state["round_index"] + 1,
            "reached": reached,
            "first_round_done": True,
        }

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
            result[state["alive"][0]] = "champion"
        return result
