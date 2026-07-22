"""Chronological, no-leakage backtesting.

For each target competition (e.g. one World Cup, one NBA playoff year),
Elo is frozen at the instant that competition's first match happens, using
only results that occurred strictly before it. Every match in that
competition is then scored against that one frozen snapshot, never against
ratings that have already seen the competition's own results. This is what
makes the resulting Brier score honest instead of hindsight-biased.
"""
from sportelo.core.calibration import BacktestReport, Prediction
from sportelo.core.elo import EloEngine, expected


def win_draw_loss_probs(rating_home, rating_away, draw_model=None):
    """Convert two Elo ratings into an outcome distribution. Without a
    draw_model the sport is assumed to have no draws (basketball, a
    knockout series). With one, it returns a three-way H/D/A split."""
    e = expected(rating_home, rating_away)
    if draw_model is None:
        return {"H": e, "A": 1 - e}
    draw = min(max(draw_model(e), 0.0), 0.98)
    return {"H": e * (1 - draw), "D": draw, "A": (1 - e) * (1 - draw)}


def soccer_draw_model(win_prob):
    """Draw probability tends to peak in even matchups and shrink as one
    side becomes a heavy favorite. Curve shape and clamp range come from
    the reference World Cup backtest this module was extracted from."""
    skew = abs(2 * win_prob - 1)
    draw = 0.28 * (1 - skew) ** 1.2 + 0.15 * (1 - skew)
    return min(0.34, max(0.12, draw))


def nfl_draw_model(win_prob):
    """NFL ties are vanishingly rare (about 0.2% of games in 1999-2025,
    all in the regular season since playoff games can't end tied). Modeled
    as a small probability that peaks for perfectly even matchups. This
    exists mainly so backtest scoring can represent the handful of real
    ties without asserting a two-outcome world; it barely moves any
    number."""
    skew = abs(2 * win_prob - 1)
    return min(0.004, max(0.0005, 0.004 * (1 - skew)))


def run_backtest(matches, targets, config=None, draw_model=None):
    """matches: full chronological match history (any date range) used to
    build up Elo, not just the matches being scored.
    targets: list of {"label": str, "predicate": Match -> bool} picking
      out the matches to score as one group (e.g. one tournament).
    Returns a BacktestReport with one Prediction per scored match and a
    per-target accuracy breakdown in `per_group`.
    """
    matches_sorted = sorted(matches, key=lambda m: m.date)
    base_rating = (config.base_rating if config else 1500.0)

    first_date = {}
    for t in targets:
        for m in matches_sorted:
            if t["predicate"](m):
                first_date[t["label"]] = m.date
                break

    snapshots = {}
    engine = EloEngine(config)
    pending = dict(first_date)
    for m in matches_sorted:
        for label, date in list(pending.items()):
            if m.date >= date:
                snapshots[label] = engine.snapshot()
                del pending[label]
        engine.update(m.home, m.away, m.home_score, m.away_score, category=m.category or None, neutral=m.neutral)
    for label in pending:
        snapshots[label] = engine.snapshot()

    predictions = []
    per_group_correct = {}
    per_group_total = {}
    for t in targets:
        label = t["label"]
        base = snapshots.get(label, {})
        correct = total = 0
        for m in matches_sorted:
            if not t["predicate"](m):
                continue
            rh = base.get(m.home, base_rating)
            ra = base.get(m.away, base_rating)
            probs = win_draw_loss_probs(rh, ra, draw_model)
            predictions.append(Prediction(probs=probs, actual=m.outcome))
            total += 1
            if max(probs, key=probs.get) == m.outcome:
                correct += 1
        per_group_correct[label] = correct
        per_group_total[label] = total

    per_group = {
        label: (per_group_correct[label] / per_group_total[label] if per_group_total[label] else 0.0)
        for label in per_group_correct
    }
    return BacktestReport(label="backtest", predictions=predictions, per_group=per_group)
