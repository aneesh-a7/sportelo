"""Generic CSV match ingestion. Column names vary by data source (a soccer
results CSV calls it "tournament", an NBA one might call it "series" or
have no such column at all), so the mapping is configurable instead of
hardcoded to any one sport's export format.
"""
import csv

from sportelo.adapters.schema import Match

DEFAULT_COLUMNS = {
    "date": "date",
    "home": "home_team",
    "away": "away_team",
    "home_score": "home_score",
    "away_score": "away_score",
    "category": "category",
    "neutral": "neutral",
    "season": "season",
}

MISSING_SCORE_MARKERS = {"", "NA", "N/A", "None"}
DEFAULT_TRUE_VALUES = {"TRUE", "true", "True", "1", "Y", "yes", "Yes"}


def load_matches(path, columns=None, registry=None, encoding="utf-8", neutral_values=None):
    """Read a CSV of match results into a list of Match objects.

    `columns` overrides column names per logical field (see
    DEFAULT_COLUMNS); set a field to None if the source doesn't have it.
    `registry`, if given, canonicalizes team names via
    `TeamRegistry.canonicalize` and raises loudly on any name it doesn't
    recognize, rather than silently seeding a fresh rating for a typo.
    `neutral_values` overrides which values of the neutral column mean
    "neutral site" (default is boolean-ish TRUE/1/yes). NFL data, for
    example, uses a `location` column where "Neutral" is the flag and
    "Home" is not, so pass `{"Neutral"}`.
    """
    cols = {**DEFAULT_COLUMNS, **(columns or {})}
    truthy = neutral_values if neutral_values is not None else DEFAULT_TRUE_VALUES
    matches = []
    with open(path, encoding=encoding, newline="") as f:
        for row in csv.DictReader(f):
            hs_raw = row.get(cols["home_score"]) if cols["home_score"] else None
            as_raw = row.get(cols["away_score"]) if cols["away_score"] else None
            if hs_raw in MISSING_SCORE_MARKERS or as_raw in MISSING_SCORE_MARKERS or hs_raw is None or as_raw is None:
                continue  # unplayed fixture or missing result

            home = row[cols["home"]]
            away = row[cols["away"]]
            if registry is not None:
                home = registry.canonicalize(home)
                away = registry.canonicalize(away)

            neutral = False
            if cols["neutral"]:
                neutral = row.get(cols["neutral"], "") in truthy

            matches.append(
                Match(
                    date=row[cols["date"]],
                    home=home,
                    away=away,
                    home_score=float(hs_raw),
                    away_score=float(as_raw),
                    category=row.get(cols["category"], "") if cols["category"] else "",
                    neutral=neutral,
                    season=row.get(cols["season"], "") if cols["season"] else "",
                )
            )
    return matches


def teams_in(matches):
    """Every distinct team name appearing in `matches`, home or away."""
    return {m.home for m in matches} | {m.away for m in matches}
