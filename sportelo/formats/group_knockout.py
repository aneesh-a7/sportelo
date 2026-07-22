"""Group stage -> knockout: the World Cup / Euros shape. Each group plays
a single round robin; the top `advance_per_group` teams per group (by
points, with ties broken randomly since this format doesn't model
scorelines, only match results) advance automatically. An optional
`wildcard_slots` fills out the bracket with the best-ranked non-automatic
qualifiers across all groups, ranked by points -- this is what lets a
12-group, top-2-plus-8-best-thirds format (2026 World Cup) reach a
power-of-two knockout bracket, which a plain "N per group" rule can't do
on its own.

Faithfully replicating a governing body's actual draw rules (FIFA's crossed
groups, seeding pots, etc.) is out of scope here; the default seeding just
crosses the top half of the advancing field against the bottom half. Pass
your own `seed_knockout` if a competition needs its real draw rules.
"""
from sportelo.formats.base import TournamentFormat
from sportelo.formats.single_elim import SingleElimFormat


def seed_by_group_order(advancers_by_group, wildcards=()):
    """Default knockout seeding: all group winners (in group-name order),
    then all runners-up (in group-name order, including any deeper slots
    like third place), then wildcards, then crossed top-half vs
    bottom-half so no bracket half is all winners or all lower seeds."""
    groups = sorted(advancers_by_group)
    ranked = []
    for slot in range(max(len(v) for v in advancers_by_group.values())):
        for g in groups:
            teams = advancers_by_group[g]
            if slot < len(teams):
                ranked.append(teams[slot])
    ranked.extend(wildcards)
    n = len(ranked)
    seeds = []
    for i in range(n // 2):
        seeds.append(ranked[i])
        seeds.append(ranked[n - 1 - i])
    return seeds


class GroupKnockoutFormat(TournamentFormat):
    def __init__(self, groups, advance_per_group=2, wildcard_slots=0, knockout_best_of=1,
                 seed_knockout=None, knockout_round_labels=None,
                 points=(3, 1, 0)):
        self.groups = {g: list(teams) for g, teams in groups.items()}
        self.advance_per_group = advance_per_group
        self.wildcard_slots = wildcard_slots
        self.knockout_best_of = knockout_best_of
        self.seed_knockout = seed_knockout or seed_by_group_order
        self.win_pts, self.draw_pts, self.loss_pts = points

        n_advancers = len(self.groups) * advance_per_group + wildcard_slots
        if n_advancers < 2 or (n_advancers & (n_advancers - 1)) != 0:
            raise ValueError(
                "groups * advance_per_group + wildcard_slots must be a power of two for a knockout bracket"
            )
        n_ko_rounds = n_advancers.bit_length() - 1
        self.knockout_round_labels = list(knockout_round_labels) if knockout_round_labels else [
            f"knockout_round_{i + 1}" for i in range(n_ko_rounds)
        ]

    def entrants(self):
        return [t for teams in self.groups.values() for t in teams]

    def initial_state(self):
        return {"stage": "groups"}

    def _knockout_format(self, seeds):
        return SingleElimFormat(seeds, best_of=self.knockout_best_of, round_labels=self.knockout_round_labels)

    def simulate_round(self, state, sim):
        if state["stage"] == "groups":
            return self._simulate_group_stage(sim)

        ko = self._knockout_format(state["knockout_seeds"])
        new_ko_state = ko.simulate_round(state["knockout_state"], sim)
        reached = dict(state["reached"])
        reached.update(new_ko_state["reached"])
        return {
            "stage": "knockout",
            "knockout_seeds": state["knockout_seeds"],
            "knockout_state": new_ko_state,
            "reached": reached,
        }

    def _simulate_group_stage(self, sim):
        reached = {}
        advancers_by_group = {}
        wildcard_candidates = []  # (points, rng_tiebreak, team)

        for g, teams in self.groups.items():
            points = {t: 0 for t in teams}
            for i in range(len(teams)):
                for j in range(i + 1, len(teams)):
                    a, b = teams[i], teams[j]
                    result = sim.result(a, b)
                    if result == "A":
                        points[a] += self.win_pts
                        points[b] += self.loss_pts
                    elif result == "B":
                        points[b] += self.win_pts
                        points[a] += self.loss_pts
                    else:
                        points[a] += self.draw_pts
                        points[b] += self.draw_pts

            ranked = sorted(teams, key=lambda t: (-points[t], sim.rng.random()))
            for t in ranked:
                reached[t] = "group_stage"
            advancers_by_group[g] = ranked[: self.advance_per_group]

            if self.wildcard_slots and len(ranked) > self.advance_per_group:
                candidate = ranked[self.advance_per_group]
                wildcard_candidates.append((points[candidate], sim.rng.random(), candidate))

        wildcards = []
        if self.wildcard_slots:
            wildcard_candidates.sort(key=lambda c: (-c[0], c[1]))
            wildcards = [c[2] for c in wildcard_candidates[: self.wildcard_slots]]
            for t in wildcards:
                reached[t] = "group_stage_wildcard"

        knockout_seeds = self.seed_knockout(advancers_by_group, wildcards)
        ko = self._knockout_format(knockout_seeds)
        return {
            "stage": "knockout",
            "knockout_seeds": knockout_seeds,
            "knockout_state": ko.initial_state(),
            "reached": reached,
        }

    def is_complete(self, state):
        if state["stage"] != "knockout":
            return False
        return self._knockout_format(state["knockout_seeds"]).is_complete(state["knockout_state"])

    def winner(self, state):
        return self._knockout_format(state["knockout_seeds"]).winner(state["knockout_state"])

    def progress(self, state):
        result = dict(state.get("reached", {}))
        if self.is_complete(state):
            result[self.winner(state)] = "champion"
        return result
