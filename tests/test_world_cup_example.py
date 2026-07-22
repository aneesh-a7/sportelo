"""Regression test for the exact bug this project was built to stop
happening silently: a team name spelled one way in the historical results
CSV and another way in the 2026 fixture list (most notably "United States"
vs "USA") quietly seeding a fresh, wrong rating instead of continuing the
team's real one. Every team in both real data sources must resolve to
exactly one canonical name through data/aliases/soccer.json, or this test
fails loudly -- which is the point.
"""
import json
from pathlib import Path

import pytest

from sportelo.adapters.csv_source import load_matches, teams_in
from sportelo.core.normalize import TeamRegistry, UnknownTeamError

REPO_ROOT = Path(__file__).resolve().parent.parent
ALIASES = REPO_ROOT / "data" / "aliases" / "soccer.json"
RESULTS_CSV = REPO_ROOT / "examples" / "world_cup_2026" / "data" / "intl_results.csv"
WORLDCUP_JSON = REPO_ROOT / "examples" / "world_cup_2026" / "data" / "worldcup2026.json"
COLUMNS = REPO_ROOT / "examples" / "world_cup_2026" / "data" / "columns.json"


def _wc2026_entrants():
    data = json.loads(WORLDCUP_JSON.read_text(encoding="utf-8"))
    teams = set()
    for m in data["matches"]:
        teams.add(m["team1"])
        teams.add(m["team2"])
    return teams


@pytest.mark.skipif(not WORLDCUP_JSON.exists(), reason="World Cup example data not present")
def test_every_2026_entrant_resolves_through_the_alias_table():
    registry = TeamRegistry.from_file(ALIASES)
    registry.validate_all(_wc2026_entrants())  # raises UnknownTeamError if anything is missing


@pytest.mark.skipif(not RESULTS_CSV.exists(), reason="World Cup example data not present")
def test_loading_results_csv_with_registry_never_raises():
    registry = TeamRegistry.from_file(ALIASES)
    columns = json.loads(COLUMNS.read_text(encoding="utf-8"))
    matches = load_matches(RESULTS_CSV, columns=columns, registry=registry)
    assert len(matches) > 40_000  # sanity check we loaded the real dataset, not a stub


def test_usa_and_united_states_collapse_to_one_canonical_name():
    registry = TeamRegistry.from_file(ALIASES)
    assert registry.canonicalize("USA") == registry.canonicalize("United States")


@pytest.mark.skipif(not WORLDCUP_JSON.exists(), reason="World Cup example data not present")
def test_unmapped_2026_entrant_fails_loudly_not_silently():
    # A deliberately incomplete registry (missing the USA alias) must raise
    # on the first unmapped name it hits, rather than quietly seeding a
    # fresh 1500 rating for what the engine would otherwise think is a
    # brand-new team.
    incomplete = TeamRegistry({"Bosnia & Herzegovina": ["Bosnia and Herzegovina"]})
    with pytest.raises(UnknownTeamError):
        incomplete.validate_all(_wc2026_entrants())
