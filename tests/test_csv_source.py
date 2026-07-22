import json

import pytest

from sportelo.adapters.csv_source import load_matches, teams_in
from sportelo.core.normalize import TeamRegistry, UnknownTeamError


@pytest.fixture
def csv_path(tmp_path):
    path = tmp_path / "matches.csv"
    path.write_text(
        "date,home_team,away_team,home_score,away_score,category,neutral\n"
        "2020-01-01,USA,Mexico,2,1,friendly,FALSE\n"
        "2020-02-01,Mexico,USA,0,0,friendly,FALSE\n"
        "2020-03-01,USA,Canada,,,friendly,FALSE\n",  # unplayed, should be skipped
        encoding="utf-8",
    )
    return path


def test_load_matches_skips_unplayed_fixtures(csv_path):
    matches = load_matches(csv_path)
    assert len(matches) == 2


def test_load_matches_parses_scores_and_neutral_flag(csv_path):
    matches = load_matches(csv_path)
    first = matches[0]
    assert first.home == "USA"
    assert first.home_score == 2.0
    assert first.away_score == 1.0
    assert first.neutral is False
    assert first.outcome == "H"


def test_teams_in_collects_home_and_away():
    from sportelo.adapters.schema import Match

    matches = [Match(date="2020-01-01", home="A", away="B", home_score=1, away_score=0)]
    assert teams_in(matches) == {"A", "B"}


def test_load_matches_raises_on_unregistered_team_name(csv_path):
    registry = TeamRegistry({"United States": ["USA"]})  # "Mexico" is not registered
    with pytest.raises(UnknownTeamError):
        load_matches(csv_path, registry=registry)


def test_load_matches_canonicalizes_through_registry(csv_path):
    registry = TeamRegistry({"United States": ["USA"], "Mexico": [], "Canada": []})
    matches = load_matches(csv_path, registry=registry)
    assert matches[0].home == "United States"


def test_load_matches_respects_column_overrides(tmp_path):
    path = tmp_path / "custom.csv"
    path.write_text(
        "d,h,a,hs,as\n2020-01-01,X,Y,3,1\n",
        encoding="utf-8",
    )
    columns = {"date": "d", "home": "h", "away": "a", "home_score": "hs", "away_score": "as",
               "category": None, "neutral": None, "season": None}
    matches = load_matches(path, columns=columns)
    assert len(matches) == 1
    assert matches[0].home == "X"
    assert matches[0].category == ""
