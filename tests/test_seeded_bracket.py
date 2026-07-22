import pytest

from sportelo.formats.conference_playoff import ConferencePlayoffFormat
from sportelo.formats.seeded_bracket import SeededBracketFormat


def _run(fmt, sim):
    state = fmt.initial_state()
    while not fmt.is_complete(state):
        state = fmt.simulate_round(state, sim)
    return state


def test_seeded_bracket_no_byes_power_of_two(dummy_sim):
    # dummy_sim: alphabetically-first team always wins.
    fmt = SeededBracketFormat(["A", "B", "C", "D"], byes=0, round_labels=["semifinal", "final"])
    state = _run(fmt, dummy_sim)
    assert fmt.winner(state) == "A"


def test_seeded_bracket_seven_team_nfl_shape(dummy_sim):
    # 7 seeds, 1 bye: top seed sits out round 1 while 6 play, then rejoins.
    seeds = ["S1", "S2", "S3", "S4", "S5", "S6", "S7"]
    fmt = SeededBracketFormat(seeds, byes=1, round_labels=["wildcard", "divisional", "conference"])
    state = _run(fmt, dummy_sim)
    # dummy_sim makes the "smallest" label win every game; S1 is smallest,
    # never loses, and its bye means it can't be eliminated in round 1.
    assert fmt.winner(state) == "S1"


def test_seeded_bracket_reseeds_highest_vs_lowest():
    # A simulator that lets us watch who plays whom: record every pairing.
    class RecordingSim:
        def __init__(self):
            import random
            self.rng = random.Random(0)
            self.pairings = []

        def winner(self, a, b, neutral=None):
            self.pairings.append((a, b))
            return a  # first arg (higher seed) always advances

        def win_prob(self, a, b, neutral=None):
            return 1.0

    seeds = ["S1", "S2", "S3", "S4", "S5", "S6", "S7"]
    fmt = SeededBracketFormat(seeds, byes=1, round_labels=["wc", "div", "conf"])
    sim = RecordingSim()
    _run(fmt, sim)

    # Round 1 (wildcard): S1 byes; remaining S2..S7 reseed 2v7, 3v6, 4v5.
    assert ("S2", "S7") in sim.pairings
    assert ("S3", "S6") in sim.pairings
    assert ("S4", "S5") in sim.pairings
    # Round 2 (divisional): survivors S1,S2,S3,S4 -> S1 hosts lowest (S4).
    assert ("S1", "S4") in sim.pairings


def test_seeded_bracket_rejects_odd_first_round():
    # 6 seeds with 1 bye leaves 5 playing round 1 -- odd, can't pair.
    with pytest.raises(ValueError):
        SeededBracketFormat(["A", "B", "C", "D", "E", "F"], byes=1)


def test_seeded_bracket_rejects_non_power_of_two_after_first_round():
    # 6 seeds, 0 byes -> 3 survivors after round 1, not a power of two.
    with pytest.raises(ValueError):
        SeededBracketFormat(["A", "B", "C", "D", "E", "F"], byes=0)


def test_conference_playoff_two_seven_team_conferences(dummy_sim):
    conferences = {
        "AFC": ["A1", "A2", "A3", "A4", "A5", "A6", "A7"],
        "NFC": ["N1", "N2", "N3", "N4", "N5", "N6", "N7"],
    }
    fmt = ConferencePlayoffFormat(conferences, byes=1,
                                  round_labels=["wildcard", "divisional", "conference"])
    state = _run(fmt, dummy_sim)
    # dummy_sim: alphabetically-first wins. "A1" beats "N1" in the final.
    assert fmt.winner(state) == "A1"
    progress = fmt.progress(state)
    assert progress["A1"] == "champion"
    assert progress["N1"] == "won_conference"


def test_conference_playoff_rejects_wrong_conference_count():
    with pytest.raises(ValueError):
        ConferencePlayoffFormat({"OnlyOne": ["A", "B"]})


def test_conference_playoff_final_is_neutral_site():
    # A simulator that records the neutral flag of each game it resolves.
    class FlagSim:
        def __init__(self):
            import random
            self.rng = random.Random(0)
            self.neutral_flags = []

        def winner(self, a, b, neutral=None):
            self.neutral_flags.append(neutral)
            return a

        def win_prob(self, a, b, neutral=None):
            return 1.0

    conferences = {"AFC": ["A1", "A2"], "NFC": ["N1", "N2"]}
    fmt = ConferencePlayoffFormat(conferences, byes=0, round_labels=["conference"])
    sim = FlagSim()
    _run(fmt, sim)
    # The very last game is the championship; it must be flagged neutral.
    assert sim.neutral_flags[-1] is True
