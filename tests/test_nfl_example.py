"""Regression tests for the NFL example: the same "every team resolves to
one canonical name, loudly" guarantee as the World Cup example, plus a
check that the relocated-franchise aliases (the NFL analog of the
USA/United States mismatch) actually collapse old and new codes onto one
rating history.
"""
import csv
import json
from pathlib import Path

import pytest

from sportelo.adapters.csv_source import load_matches, teams_in
from sportelo.core.normalize import TeamRegistry, UnknownTeamError

REPO_ROOT = Path(__file__).resolve().parent.parent
ALIASES = REPO_ROOT / "data" / "aliases" / "nfl.json"
GAMES_CSV = REPO_ROOT / "examples" / "nfl" / "data" / "nfl_games.csv"
COLUMNS = REPO_ROOT / "examples" / "nfl" / "data" / "columns.json"

pytestmark = pytest.mark.skipif(not GAMES_CSV.exists(), reason="NFL example data not present")


def _columns():
    return json.loads(COLUMNS.read_text(encoding="utf-8"))


def test_every_team_code_resolves_through_alias_table():
    registry = TeamRegistry.from_file(ALIASES)
    with open(GAMES_CSV, encoding="utf-8") as f:
        codes = set()
        for row in csv.DictReader(f):
            codes.add(row["home_team"])
            codes.add(row["away_team"])
    registry.validate_all(codes)  # raises if any code is unmapped


def test_relocated_franchises_collapse_to_one_canonical():
    registry = TeamRegistry.from_file(ALIASES)
    # Same franchise, different era codes -> one canonical rating history.
    assert registry.canonicalize("SD") == registry.canonicalize("LAC")
    assert registry.canonicalize("OAK") == registry.canonicalize("LV")
    assert registry.canonicalize("STL") == registry.canonicalize("LA")


def test_loading_games_with_registry_yields_32_current_teams():
    registry = TeamRegistry.from_file(ALIASES)
    matches = load_matches(GAMES_CSV, columns=_columns(), registry=registry,
                           neutral_values={"Neutral"})
    assert len(matches) > 6000
    # After canonicalization the league is exactly its 32 current franchises,
    # not 35 (the three relocated codes must have folded in).
    assert len(teams_in(matches)) == 32


def test_neutral_site_games_flagged_from_location_column():
    registry = TeamRegistry.from_file(ALIASES)
    matches = load_matches(GAMES_CSV, columns=_columns(), registry=registry,
                           neutral_values={"Neutral"})
    # Some games (international series, a neutral-site Super Bowl era) are
    # neutral; the vast majority are not.
    neutral = [m for m in matches if m.neutral]
    assert 0 < len(neutral) < len(matches) // 2


def test_incomplete_registry_still_fails_loudly():
    incomplete = TeamRegistry({"Kansas City Chiefs": ["KC"]})
    with pytest.raises(UnknownTeamError):
        incomplete.canonicalize("SEA")
