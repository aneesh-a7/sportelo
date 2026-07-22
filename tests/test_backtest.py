import pytest

from sportelo.adapters.schema import Match
from sportelo.core.backtest import run_backtest, soccer_draw_model, win_draw_loss_probs
from sportelo.core.elo import EloConfig


def _match(date, home, away, hs, as_, category="league"):
    return Match(date=date, home=home, away=away, home_score=hs, away_score=as_, category=category)


def test_win_draw_loss_probs_without_draw_model_is_binary():
    probs = win_draw_loss_probs(1600, 1400, draw_model=None)
    assert set(probs) == {"H", "A"}
    assert probs["H"] + probs["A"] == pytest.approx(1.0)


def test_win_draw_loss_probs_with_draw_model_is_three_way():
    probs = win_draw_loss_probs(1500, 1500, draw_model=soccer_draw_model)
    assert set(probs) == {"H", "D", "A"}
    assert sum(probs.values()) == pytest.approx(1.0)
    assert probs["D"] > 0


def test_run_backtest_scores_only_target_matches_with_frozen_snapshot():
    # Two pre-history matches that should shape the frozen rating, then a
    # "target" match that must be scored using ratings as of just before it.
    matches = [
        _match("2020-01-01", "A", "B", 3, 0, category="friendly"),
        _match("2020-06-01", "A", "B", 3, 0, category="friendly"),
        _match("2021-01-01", "A", "B", 1, 0, category="championship"),
    ]
    targets = [{"label": "2021", "predicate": lambda m: m.category == "championship"}]

    report = run_backtest(matches, targets, config=EloConfig(k_factor=32))

    assert report.n == 1
    assert report.per_group == {"2021": 1.0}  # model should favor A, who won
    assert report.predictions[0].actual == "H"


def test_run_backtest_ignores_matches_outside_every_target():
    matches = [
        _match("2020-01-01", "A", "B", 3, 0, category="friendly"),
        _match("2021-01-01", "A", "B", 1, 0, category="championship"),
    ]
    targets = [{"label": "champ", "predicate": lambda m: m.category == "championship"}]
    report = run_backtest(matches, targets)
    assert report.n == 1


def test_run_backtest_handles_empty_target_gracefully():
    matches = [_match("2020-01-01", "A", "B", 1, 0)]
    targets = [{"label": "nothing_matches", "predicate": lambda m: False}]
    report = run_backtest(matches, targets)
    assert report.per_group == {"nothing_matches": 0.0}
