"""`sportelo` command-line entry point.

Every subcommand here is a thin wrapper around a library call -- fit()
loads data and calls core.elo.fit, simulate loads ratings and calls
core.montecarlo.simulate, and so on. Anything the CLI can do, an import of
sportelo.core can do too; nothing meaningful lives only in argparse glue.
"""
import argparse
import json
import sys

from sportelo.adapters.csv_source import load_matches
from sportelo.core.backtest import nfl_draw_model, run_backtest, soccer_draw_model
from sportelo.core.elo import EloConfig, fit as fit_elo, margin_of_victory_multiplier
from sportelo.core.montecarlo import simulate as run_simulation
from sportelo.core.normalize import TeamRegistry
from sportelo.formats.conference_playoff import ConferencePlayoffFormat
from sportelo.formats.group_knockout import GroupKnockoutFormat
from sportelo.formats.round_robin import RoundRobinFormat
from sportelo.formats.seeded_bracket import SeededBracketFormat
from sportelo.formats.single_elim import SingleElimFormat
from sportelo.viz.bracket_html import build_bracket_html
from sportelo.viz.calibration_chart import render_report_html

MOV_PRESETS = {
    "none": None,
    "soccer": margin_of_victory_multiplier([(0, 1.0), (2, 1.5), (3, 1.75)]),
}

DRAW_MODELS = {
    "none": None,
    "soccer": soccer_draw_model,
    "nfl": nfl_draw_model,
}


def _soccer_k_fallback(category):
    """Catch-all K for competition names not worth listing individually in
    k_overrides (hundreds of "X qualification" / "X friendly" variants)."""
    name = category.lower()
    if "qualification" in name:
        return 40.0
    if "friendly" in name:
        return 20.0
    if "cup" in name or "championship" in name or "nations" in name:
        return 40.0
    return 30.0


K_FALLBACK_PRESETS = {
    "none": None,
    "soccer": _soccer_k_fallback,
}


def _load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _build_config(args):
    return EloConfig(
        base_rating=args.base_rating,
        k_factor=args.k_factor,
        home_advantage=args.home_advantage,
        mov_multiplier=MOV_PRESETS[args.mov],
        k_overrides=_load_json(args.k_overrides_file) if args.k_overrides_file else {},
        k_fallback=K_FALLBACK_PRESETS[args.k_fallback],
    )


def _build_registry(args):
    return TeamRegistry.from_file(args.aliases) if args.aliases else None


def _build_format(spec):
    kind = spec["format"]
    if kind == "single_elim":
        return SingleElimFormat(
            spec["seeds"],
            best_of=spec.get("best_of", 1),
            round_labels=spec.get("round_labels"),
        )
    if kind == "group_knockout":
        return GroupKnockoutFormat(
            spec["groups"],
            advance_per_group=spec.get("advance_per_group", 2),
            wildcard_slots=spec.get("wildcard_slots", 0),
            knockout_best_of=spec.get("knockout_best_of", 1),
            knockout_round_labels=spec.get("knockout_round_labels"),
        )
    if kind == "round_robin":
        return RoundRobinFormat(
            spec["teams"],
            double_round=spec.get("double_round", True),
            fixtures=spec.get("fixtures"),
        )
    if kind == "seeded_bracket":
        return SeededBracketFormat(
            spec["seeds"],
            byes=spec.get("byes", 0),
            best_of=spec.get("best_of", 1),
            round_labels=spec.get("round_labels"),
        )
    if kind == "conference_playoff":
        return ConferencePlayoffFormat(
            spec["conferences"],
            byes=spec.get("byes", 0),
            best_of=spec.get("best_of", 1),
            round_labels=spec.get("round_labels"),
            conference_label=spec.get("conference_label", "won_conference"),
            final_label=spec.get("final_label", "champion"),
        )
    raise ValueError(f"unknown tournament format {kind!r}")


def _load_matches(args):
    registry = _build_registry(args)
    columns = _load_json(args.columns_file) if args.columns_file else None
    neutral_values = set(args.neutral_values) if args.neutral_values else None
    return load_matches(args.data, columns=columns, registry=registry, neutral_values=neutral_values)


def cmd_fit(args):
    matches = _load_matches(args)
    if not matches:
        sys.exit(f"no matches loaded from {args.data}")

    config = _build_config(args)
    engine = fit_elo(matches, config)

    out = {
        "config": {
            "base_rating": config.base_rating,
            "k_factor": config.k_factor,
            "home_advantage": config.home_advantage,
            "mov": args.mov,
            "k_overrides": config.k_overrides,
        },
        "ratings": {team: round(r, 2) for team, r in engine.snapshot().items()},
        "matches_trained": len(matches),
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, sort_keys=True)
    print(f"fit {len(matches)} matches, {len(out['ratings'])} teams -> {args.out}")


def cmd_backtest(args):
    matches = _load_matches(args)
    if not matches:
        sys.exit(f"no matches loaded from {args.data}")

    target_specs = _load_json(args.targets)
    targets = []
    for t in target_specs:
        label = t["label"]

        def predicate(m, t=t):
            if "category" in t and m.category != t["category"]:
                return False
            if "categories" in t and m.category not in t["categories"]:
                return False
            if "season" in t and m.season != str(t["season"]):
                return False
            if "date_prefix" in t and not m.date.startswith(t["date_prefix"]):
                return False
            if "date_from" in t and m.date < t["date_from"]:
                return False
            if "date_to" in t and m.date > t["date_to"]:
                return False
            return True

        targets.append({"label": label, "predicate": predicate})

    config = _build_config(args)
    draw_model = DRAW_MODELS[args.draw_model]
    report = run_backtest(matches, targets, config=config, draw_model=draw_model)

    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(report.as_dict(), f, indent=2, sort_keys=True)

    html = render_report_html(report, title=args.title)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"scored {report.n} matches across {len(targets)} targets -> {args.out}")
    print(f"  brier={report.brier():.4f}  favorite_baseline={report.favorite_baseline_brier():.4f}"
          f"  coin_flip={report.coin_flip_brier():.4f}  accuracy={report.accuracy():.1%}")
    for label, acc in report.per_group.items():
        print(f"  {label}: {acc:.1%} accuracy")


def cmd_simulate(args):
    ratings_doc = _load_json(args.ratings)
    ratings = ratings_doc["ratings"]
    spec = _load_json(args.tournament)
    fmt = _build_format(spec)

    # Home advantage must match what the ratings were fit with, or the
    # non-neutral odds won't be self-consistent. Default to the value
    # stored in the ratings file; --home-advantage overrides it.
    if args.home_advantage is not None:
        home_advantage = args.home_advantage
    else:
        home_advantage = ratings_doc.get("config", {}).get("home_advantage", 0.0)

    result = run_simulation(
        fmt,
        ratings,
        runs=args.runs,
        seed=args.seed,
        neutral=args.neutral,
        draw_model=DRAW_MODELS[args.draw_model],
        home_advantage=home_advantage,
    )

    out = {
        "runs": result.runs,
        "champion_odds": {t: round(result.win_prob(t), 4) for t in fmt.entrants()},
        "stage_odds": {
            t: {label: round(count / result.runs, 4) for label, count in stages.items()}
            for t, stages in result.stage_counts.items()
        },
    }
    metric_averages = result.metric_averages()
    if metric_averages:
        out["projected"] = {
            t: {name: round(val, 2) for name, val in metrics.items()}
            for t, metrics in metric_averages.items()
        }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, sort_keys=True)

    print(f"{result.runs:,} simulations -> {args.out}")
    if metric_averages and "wins" in next(iter(metric_averages.values())):
        # A league-style run: rank by projected wins, the natural output.
        ranked = sorted(metric_averages.items(), key=lambda kv: -kv[1]["wins"])[:12]
        for team, m in ranked:
            title = result.win_prob(team)
            print(f"  {team:<20} {m['wins']:>5.1f} proj wins   ({title:.1%} best record)")
    else:
        ranked = sorted(out["champion_odds"].items(), key=lambda kv: -kv[1])[:12]
        for team, p in ranked:
            print(f"  {team:<20} {p:.1%}")


def cmd_build_bracket(args):
    ratings_doc = _load_json(args.ratings)
    ratings = ratings_doc["ratings"]
    base_rating = ratings_doc.get("config", {}).get("base_rating", 1500.0)

    if args.tournament:
        spec = _load_json(args.tournament)
        if spec["format"] != "single_elim":
            sys.exit("build-bracket needs a single_elim spec (or pass --seeds directly)")
        seeds = spec["seeds"]
        best_of = spec.get("best_of", 1)
        round_labels = spec.get("round_labels")
    elif args.seeds:
        seeds = _load_json(args.seeds)
        best_of = args.best_of
        round_labels = _load_json(args.round_labels) if args.round_labels else None
    else:
        sys.exit("build-bracket needs either --tournament or --seeds")

    fmt = SingleElimFormat(seeds, best_of=best_of, round_labels=round_labels)

    def win_prob(a, b):
        ra, rb = ratings.get(a, base_rating), ratings.get(b, base_rating)
        return 1.0 / (1.0 + 10 ** ((rb - ra) / 400.0))

    html = build_bracket_html(fmt.seeds, fmt.round_labels, win_prob, title=args.title)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"wrote interactive bracket for {len(seeds)} teams -> {args.out}")


def _add_data_args(p):
    p.add_argument("--data", required=True, help="CSV of historical match results")
    p.add_argument("--aliases", help="JSON team-name alias file (see data/aliases/*.json)")
    p.add_argument("--columns-file", help="JSON column-name overrides for the CSV")
    p.add_argument("--neutral-values", nargs="+",
                   help="values of the neutral column that mean neutral site (e.g. Neutral)")


def _add_elo_args(p):
    p.add_argument("--base-rating", type=float, default=1500.0)
    p.add_argument("--k-factor", type=float, default=32.0)
    p.add_argument("--home-advantage", type=float, default=0.0)
    p.add_argument("--mov", choices=sorted(MOV_PRESETS), default="none")
    p.add_argument("--k-overrides-file", help="JSON {category: K} overrides")
    p.add_argument("--k-fallback", choices=sorted(K_FALLBACK_PRESETS), default="none")


def build_parser():
    parser = argparse.ArgumentParser(prog="sportelo")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("fit", help="fit Elo ratings from historical match data")
    _add_data_args(p)
    _add_elo_args(p)
    p.add_argument("--out", required=True)
    p.set_defaults(func=cmd_fit)

    p = sub.add_parser("backtest", help="chronological backtest against target competitions")
    _add_data_args(p)
    _add_elo_args(p)
    p.add_argument("--targets", required=True, help="JSON list of {label, category, date_prefix, ...}")
    p.add_argument("--draw-model", choices=sorted(DRAW_MODELS), default="none")
    p.add_argument("--out", required=True, help="HTML calibration report")
    p.add_argument("--json", help="also dump raw metrics as JSON")
    p.add_argument("--title", default="Backtest Report")
    p.set_defaults(func=cmd_backtest)

    p = sub.add_parser("simulate", help="Monte Carlo simulate a tournament from fitted ratings")
    p.add_argument("--ratings", required=True)
    p.add_argument("--tournament", required=True, help="JSON tournament format spec")
    p.add_argument("--runs", type=int, default=10_000)
    p.add_argument("--seed", type=int, default=None)
    p.add_argument("--neutral", action=argparse.BooleanOptionalAction, default=True,
                   help="neutral site for every match (default); --no-neutral applies "
                        "home advantage to the home/higher-seeded side")
    p.add_argument("--home-advantage", type=float, default=None,
                   help="Elo home-field bump for non-neutral matches; defaults to the "
                        "value stored in the ratings file")
    p.add_argument("--draw-model", choices=sorted(DRAW_MODELS), default="none")
    p.add_argument("--out", required=True)
    p.set_defaults(func=cmd_simulate)

    p = sub.add_parser("build-bracket", help="render an interactive pick-em bracket page")
    p.add_argument("--ratings", required=True)
    p.add_argument("--tournament", help="JSON single_elim tournament spec")
    p.add_argument("--seeds", help="JSON seed list (alternative to --tournament)")
    p.add_argument("--round-labels", help="JSON round-label list (used with --seeds)")
    p.add_argument("--best-of", type=int, default=1)
    p.add_argument("--title", default="Bracket")
    p.add_argument("--out", required=True)
    p.set_defaults(func=cmd_build_bracket)

    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
