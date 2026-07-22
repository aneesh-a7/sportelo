import pytest

from sportelo.formats.group_knockout import GroupKnockoutFormat
from sportelo.formats.round_robin import RoundRobinFormat
from sportelo.formats.single_elim import SingleElimFormat


def test_single_elim_rejects_non_power_of_two():
    with pytest.raises(ValueError):
        SingleElimFormat(["A", "B", "C"])


def test_single_elim_rejects_mismatched_round_labels():
    with pytest.raises(ValueError):
        SingleElimFormat(["A", "B", "C", "D"], round_labels=["only_one"])


def test_single_elim_four_team_bracket(dummy_sim):
    fmt = SingleElimFormat(["A", "B", "C", "D"], round_labels=["semifinal", "final"])
    state = fmt.initial_state()
    while not fmt.is_complete(state):
        state = fmt.simulate_round(state, dummy_sim)

    assert fmt.winner(state) == "A"
    progress = fmt.progress(state)
    assert progress == {"A": "champion", "B": "semifinal", "C": "final", "D": "semifinal"}


def test_single_elim_state_is_not_mutated_in_place(dummy_sim):
    fmt = SingleElimFormat(["A", "B", "C", "D"], round_labels=["semifinal", "final"])
    state0 = fmt.initial_state()
    state1 = fmt.simulate_round(state0, dummy_sim)
    assert state0["field"] == ["A", "B", "C", "D"]
    assert state1["field"] == ["A", "C"]


def test_group_knockout_two_groups_of_two(dummy_sim):
    fmt = GroupKnockoutFormat({"A": ["T1", "T2"], "B": ["T3", "T4"]}, advance_per_group=1)
    state = fmt.initial_state()
    while not fmt.is_complete(state):
        state = fmt.simulate_round(state, dummy_sim)

    assert fmt.winner(state) == "T1"
    progress = fmt.progress(state)
    assert progress["T1"] == "champion"
    assert progress["T3"] == "knockout_round_1"
    assert progress["T2"] == "group_stage"
    assert progress["T4"] == "group_stage"


def test_group_knockout_rejects_non_power_of_two_advancers():
    # 3 groups * 1 automatic advancer = 3, not a power of two, and no
    # wildcard_slots to round it out.
    groups = {"A": ["T1", "T2"], "B": ["T3", "T4"], "C": ["T5", "T6"]}
    with pytest.raises(ValueError):
        GroupKnockoutFormat(groups, advance_per_group=1)


def test_group_knockout_wildcard_slots_reach_power_of_two(dummy_sim):
    # 3 groups * 1 automatic advancer = 3, not a power of two on its own;
    # one wildcard slot brings it to 4, mirroring how a "best third place"
    # rule fills out a bracket a flat per-group rule can't reach alone.
    groups = {"A": ["T1", "T2"], "B": ["T3", "T4"], "C": ["T5", "T6"]}
    fmt = GroupKnockoutFormat(groups, advance_per_group=1, wildcard_slots=1)
    state = fmt.initial_state()
    while not fmt.is_complete(state):
        state = fmt.simulate_round(state, dummy_sim)
    assert fmt.winner(state) is not None


def test_group_knockout_rejects_bad_wildcard_total():
    with pytest.raises(ValueError):
        GroupKnockoutFormat({"A": ["T1", "T2"], "B": ["T3", "T4"]}, advance_per_group=1, wildcard_slots=1)


def test_round_robin_winner_and_standings(dummy_sim):
    fmt = RoundRobinFormat(["A", "B", "C"], double_round=False)
    state = fmt.initial_state()
    state = fmt.simulate_round(state, dummy_sim)
    assert fmt.is_complete(state)
    assert fmt.winner(state) == "A"
    assert fmt.progress(state) == {"A": "position_1", "B": "position_2", "C": "position_3"}


def test_round_robin_entrants_matches_input_order():
    fmt = RoundRobinFormat(["Z", "Y", "X"])
    assert fmt.entrants() == ["Z", "Y", "X"]


def test_round_robin_explicit_fixtures_only_plays_given_games(dummy_sim):
    # Four teams, but a fixture list where D plays nobody. D earns zero
    # points because it never took the field -- proving the explicit
    # schedule (not an all-pairs default) drove the season. With dummy_sim
    # (alphabetically-first wins): A beats B and C -> 6pts, B beats C ->
    # 3pts, so A then B are the top two and D is stuck at the bottom.
    fmt = RoundRobinFormat(
        ["A", "B", "C", "D"],
        fixtures=[("A", "B"), ("A", "C"), ("B", "C")],
    )
    state = fmt.initial_state()
    state = fmt.simulate_round(state, dummy_sim)
    assert state["points"]["D"] == 0
    assert state["standings"][0] == "A"
    assert state["standings"][1] == "B"
    assert set(state["standings"][2:]) == {"C", "D"}


def test_round_robin_fixtures_ignores_double_round(dummy_sim):
    # With explicit fixtures, double_round shouldn't silently duplicate games.
    fmt = RoundRobinFormat(["A", "B"], double_round=True, fixtures=[("A", "B")])
    assert fmt._schedule() == [("A", "B")]
