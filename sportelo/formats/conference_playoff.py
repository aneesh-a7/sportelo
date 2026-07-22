"""Two independent seeded brackets feeding one championship game: the
full NFL playoff shape (AFC bracket + NFC bracket -> Super Bowl), and the
same shape as any two-conference league that crowns its champion with a
single final between conference winners.

Each conference is a SeededBracketFormat. Their winners meet once,
neutral-site, for the title. The championship-game label is separate from
the per-conference round labels so a team's progress reads
"won_conference" then "champion" rather than colliding round names.
"""
from sportelo.formats.base import TournamentFormat
from sportelo.formats.seeded_bracket import SeededBracketFormat


class ConferencePlayoffFormat(TournamentFormat):
    def __init__(self, conferences, byes=0, best_of=1, round_labels=None,
                 conference_label="won_conference", final_label="champion"):
        if len(conferences) != 2:
            raise ValueError("expected exactly two conferences")
        self.conference_names = list(conferences)
        self.brackets = {
            name: SeededBracketFormat(seeds, byes=byes, best_of=best_of, round_labels=round_labels)
            for name, seeds in conferences.items()
        }
        self.conference_label = conference_label
        self.final_label = final_label

    def entrants(self):
        return [t for seeds in self.brackets.values() for t in seeds.entrants()]

    def initial_state(self):
        return {
            "stage": "conferences",
            "bracket_states": {name: b.initial_state() for name, b in self.brackets.items()},
            "reached": {},
        }

    def _conferences_done(self, state):
        return all(
            self.brackets[name].is_complete(bstate)
            for name, bstate in state["bracket_states"].items()
        )

    def simulate_round(self, state, sim):
        if state["stage"] == "conferences":
            new_bracket_states = {}
            reached = dict(state["reached"])
            for name, b in self.brackets.items():
                bstate = state["bracket_states"][name]
                if not b.is_complete(bstate):
                    bstate = b.simulate_round(bstate, sim)
                new_bracket_states[name] = bstate
                reached.update(b.progress(bstate))

            if all(self.brackets[name].is_complete(bstate) for name, bstate in new_bracket_states.items()):
                for name, bstate in new_bracket_states.items():
                    reached[self.brackets[name].winner(bstate)] = self.conference_label
                return {
                    "stage": "final",
                    "bracket_states": new_bracket_states,
                    "reached": reached,
                }
            return {"stage": "conferences", "bracket_states": new_bracket_states, "reached": reached}

        # Championship game between the two conference winners. Always a
        # neutral site (the Super Bowl is), so neither finalist gets a
        # home-field edge even when the earlier rounds were home-hosted.
        finalists = [
            self.brackets[name].winner(state["bracket_states"][name])
            for name in self.conference_names
        ]
        champ = sim.winner(finalists[0], finalists[1], neutral=True)
        reached = dict(state["reached"])
        reached[champ] = self.final_label
        return {"stage": "done", "bracket_states": state["bracket_states"], "reached": reached, "champion": champ}

    def is_complete(self, state):
        return state["stage"] == "done"

    def winner(self, state):
        if not self.is_complete(state):
            raise ValueError("playoffs not complete")
        return state["champion"]

    def progress(self, state):
        return dict(state.get("reached", {}))
