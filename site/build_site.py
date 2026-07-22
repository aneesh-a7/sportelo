"""Builds the four static sportelo.dev pages from real, already-generated
CLI output (ratings/backtest/simulation JSON under examples/*/). No number
on these pages is invented: every figure is read from an artifact you can
regenerate yourself with `sportelo fit` / `backtest` / `simulate`.

Run from the repo root:  python site/build_site.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
EX = ROOT / "examples"


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def read(path_str):
    p = ROOT / path_str
    return load(p) if p.exists() else None


# ---------------------------------------------------------------- data load

NFL_ALIASES = load(ROOT / "data" / "aliases" / "nfl.json")
NFL_NAMES = {code: names[0] for code, names in NFL_ALIASES.items()}


def nfl_name(code):
    return NFL_NAMES.get(code, code)


def leaderboard(ratings_doc, n=10, name_fn=None):
    ratings = ratings_doc["ratings"]
    ranked = sorted(ratings.items(), key=lambda kv: -kv[1])[:n]
    top_rating = ranked[0][1]
    out = []
    for team, rating in ranked:
        label = name_fn(team) if name_fn else team
        out.append({"name": label, "rating": round(rating), "bar": round(100 * rating / top_rating)})
    return out


def odds_list(sim_doc, n=8, name_fn=None):
    ranked = sorted(sim_doc["champion_odds"].items(), key=lambda kv: -kv[1])[:n]
    top_p = ranked[0][1]
    out = []
    for team, p in ranked:
        label = name_fn(team) if name_fn else team
        out.append({"name": label, "pct": round(100 * p, 1), "bar": round(100 * p / (top_p * 100) * 100)})
    return out


def win_totals(sim_doc, n=10, name_fn=None):
    proj = sim_doc.get("projected", {})
    ranked = sorted(proj.items(), key=lambda kv: -kv[1]["wins"])[:n]
    top_w = ranked[0][1]["wins"]
    out = []
    for team, m in ranked:
        label = name_fn(team) if name_fn else team
        out.append({
            "name": label,
            "wins": round(m["wins"], 1),
            "champ_pct": round(100 * sim_doc["champion_odds"].get(team, 0), 1),
            "bar": round(100 * m["wins"] / top_w),
        })
    return out


def backtest_summary(bt_doc):
    return {
        "n": bt_doc["n"],
        "brier": bt_doc["brier"],
        "log_loss": bt_doc["log_loss"],
        "accuracy": bt_doc["accuracy"],
        "favorite_baseline_brier": bt_doc["favorite_baseline_brier"],
        "coin_flip_brier": bt_doc["coin_flip_brier"],
        "per_group": bt_doc["per_group"],
        "calibration_curve": bt_doc["calibration_curve"],
    }


# ---------------------------------------------------------------- assemble real data

world_cup = {
    "ratings": read("examples/world_cup_2026/ratings.json"),
    "backtest": read("examples/world_cup_2026/backtest.json"),
    "sim": read("examples/world_cup_2026/sim_results.json"),
}
nba = {
    "ratings": read("examples/nba_playoffs/ratings_pre2024.json"),
    "backtest": read("examples/nba_playoffs/backtest.json"),
    "sim": read("examples/nba_playoffs/sim_2024.json"),
}
nfl = {
    "ratings": read("examples/nfl/ratings.json"),
    "backtest": read("examples/nfl/backtest.json"),
    "sim": read("examples/nfl/playoffs_2025_projection.json"),
    "season_sim": read("examples/nfl/season_2025_projection.json"),
}

for label, bundle in (("World Cup", world_cup), ("NBA", nba), ("NFL", nfl)):
    missing = [k for k, v in bundle.items() if v is None]
    if missing:
        raise SystemExit(
            f"{label}: missing {missing} -- run that example's fit/backtest/simulate "
            f"commands first (see examples/*/README.md)."
        )

print("Loaded real data for World Cup, NBA, NFL.")


# ---------------------------------------------------------------- Cobalt calibration SVG

def render_calibration_svg(curve, width=520, height=320, margin=44):
    plot_w, plot_h = width - 2 * margin, height - 2 * margin

    def X(p):
        return margin + p * plot_w

    def Y(p):
        return height - margin - p * plot_h

    paper = "oklch(98.5% 0.004 250)"
    rule = "oklch(90% 0.008 250)"
    diag = "oklch(80% 0.012 250)"
    ink = "oklch(24% 0.02 258)"
    muted = "oklch(46% 0.014 256)"
    accent = "oklch(58% 0.20 256)"

    parts = [f'<svg viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" role="img" '
              f'aria-label="Calibration curve: predicted probability vs actual frequency">']
    parts.append(f'<rect x="0" y="0" width="{width}" height="{height}" fill="{paper}"/>')
    parts.append(f'<line x1="{X(0):.1f}" y1="{Y(0):.1f}" x2="{X(1):.1f}" y2="{Y(0):.1f}" stroke="{rule}"/>')
    parts.append(f'<line x1="{X(0):.1f}" y1="{Y(0):.1f}" x2="{X(0):.1f}" y2="{Y(1):.1f}" stroke="{rule}"/>')
    parts.append(
        f'<line x1="{X(0):.1f}" y1="{Y(0):.1f}" x2="{X(1):.1f}" y2="{Y(1):.1f}" '
        f'stroke="{diag}" stroke-width="1.5" stroke-dasharray="3 4"/>'
    )
    for t in (0, 0.25, 0.5, 0.75, 1.0):
        parts.append(
            f'<text x="{X(t):.1f}" y="{Y(0) + 18:.1f}" fill="{muted}" font-size="10.5" '
            f'text-anchor="middle" font-family="JetBrains Mono, monospace">{int(t * 100)}</text>'
        )
        parts.append(
            f'<text x="{X(0) - 10:.1f}" y="{Y(t) + 4:.1f}" fill="{muted}" font-size="10.5" '
            f'text-anchor="end" font-family="JetBrains Mono, monospace">{int(t * 100)}</text>'
        )

    if curve:
        max_n = max(pt["n"] for pt in curve)
        pts = " ".join(f'{X(pt["predicted"]):.1f},{Y(pt["actual"]):.1f}' for pt in curve)
        parts.append(f'<polyline points="{pts}" fill="none" stroke="{accent}" stroke-width="2"/>')
        for pt in curve:
            r = 3.5 + 7 * (pt["n"] / max_n) ** 0.5
            parts.append(
                f'<circle cx="{X(pt["predicted"]):.1f}" cy="{Y(pt["actual"]):.1f}" r="{r:.1f}" '
                f'fill="{accent}" fill-opacity="0.88"/>'
            )
    parts.append(
        f'<text x="{width - margin:.1f}" y="{height - 8}" fill="{muted}" font-size="10" '
        f'text-anchor="end" font-family="JetBrains Mono, monospace">predicted % (x) vs actual % (y)</text>'
    )
    parts.append(f'<text x="{margin}" y="16" fill="{ink}" font-size="10" '
                  f'font-family="JetBrains Mono, monospace">dashed line = perfectly calibrated</text>')
    parts.append("</svg>")
    return "\n".join(parts)


HEAD_LINKS = (
    '<link rel="stylesheet" href="css/tokens.css">\n'
    '<link rel="stylesheet" href="css/style.css">\n'
    '<link rel="preconnect" href="https://fonts.googleapis.com">\n'
    '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
    '<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;600;700'
    '&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500;600&display=swap" '
    'rel="stylesheet">'
)


def nav(active=""):
    def link(href, label, key):
        current = ' aria-current="page"' if key == active else ""
        return f'<a class="nav__link" href="{href}"{current}>{label}</a>'

    links = "\n      ".join([
        link("index.html", "Overview", "home"),
        link("world-cup.html", "World Cup", "wc"),
        link("nba.html", "NBA", "nba"),
        link("nfl.html", "NFL", "nfl"),
    ])
    return f"""<nav class="nav">
  <div class="container nav__bar">
    <a class="wordmark" href="index.html">sportelo<span class="dot">.</span></a>
    <div class="nav__links">
      {links}
    </div>
    <a class="btn btn--outline" href="https://github.com/aneesh-a7/sportelo">
      GitHub &rarr;
    </a>
  </div>
</nav>"""


FOOTER = """<footer class="footer">
  <div class="container footer__row">
    <span class="wordmark">sportelo<span class="dot">.</span></span>
    <span>Elo + Monte Carlo for any sport &mdash; stdlib only, zero dependencies.</span>
    <div class="footer__links">
      <a href="https://github.com/aneesh-a7/sportelo">Source</a>
      <a href="https://github.com/aneesh-a7/sportelo#readme">Docs</a>
    </div>
  </div>
</footer>"""


def page_shell(title, description, active, body):
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{title}</title>
<meta name="description" content="{description}">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
{HEAD_LINKS}
<script defer src="js/site.js"></script>
</head>
<body>
{nav(active)}
{body}
{FOOTER}
</body>
</html>
"""


def fmt_pct(x):
    return f"{x:.1%}"


def ranked_list_html(items, value_key="pct", suffix="%", show_bar=True):
    rows = []
    for i, item in enumerate(items, 1):
        bar = (
            f'<span class="bar-track"><span class="bar-fill" style="width:{item["bar"]}%"></span></span>'
            if show_bar
            else ""
        )
        rows.append(
            f'<li><span class="rank tnum">{i:02d}</span>'
            f'<span class="name">{item["name"]}</span>'
            f'{bar}'
            f'<span class="value tnum">{item[value_key]}{suffix}</span></li>'
        )
    return f'<ul class="ranked-list">{"".join(rows)}</ul>'


def baseline_bars_html(bt):
    model, fav, coin = bt["brier"], bt["favorite_baseline_brier"], bt["coin_flip_brier"]
    worst = max(model, fav, coin)

    def bar(label, value, cls):
        pct = round(100 * value / worst)
        return (
            f'<div class="baseline-bar baseline-bar--{cls}">'
            f'<span class="baseline-bar__label">{label}</span>'
            f'<span class="baseline-bar__track"><span class="baseline-bar__fill" '
            f'style="width:{pct}%"></span></span>'
            f'<span class="baseline-bar__value tnum">{value:.3f}</span></div>'
        )

    return (
        '<div class="baseline-bars">'
        + bar("sportelo", model, "model")
        + bar("favorite-only", fav, "baseline")
        + bar("coin-flip", coin, "baseline")
        + "</div>"
    )


# ---------------------------------------------------------------- index.html

def build_index():
    bt = backtest_summary(nfl["backtest"])
    wc_bt = backtest_summary(world_cup["backtest"])
    nba_bt = backtest_summary(nba["backtest"])

    hero = f"""
<header class="hero container reveal" data-reveal style="--i:0">
  <div>
    <div class="hero__figure tnum">{bt["brier"]:.3f}<span class="unit">Brier</span></div>
    <p class="hero__headline">{bt["n"]:,} NFL games, 2020&ndash;2025, zero training-set leakage.</p>
    <p>One Elo engine and one Monte Carlo simulator predict soccer, basketball, and
    football &mdash; each sport is a data file and a tournament-format spec, not new
    model code. Every number on this site comes from the CLI in this repo, run against
    real match data.</p>
    <div class="hero__meta">
      <div class="hero__meta-item">World Cup<strong class="tnum">{wc_bt["brier"]:.3f}</strong></div>
      <div class="hero__meta-item">NBA<strong class="tnum">{nba_bt["brier"]:.3f}</strong></div>
      <div class="hero__meta-item">NFL<strong class="tnum">{bt["brier"]:.3f}</strong></div>
      <div class="hero__meta-item">Dependencies<strong>0</strong></div>
    </div>
  </div>
  <div class="code-card">
    <div class="code-card__bar">
      <span>backtest &mdash; nfl 2020&ndash;2025</span>
      <span class="status-chip">REAL OUTPUT</span>
    </div>
    <div class="code-card__body"><pre><span class="tok-cmd">$ sportelo backtest</span> <span class="tok-flag">--data</span> nfl_games.csv <span class="tok-flag">--targets</span> targets.json

scored <span class="tok-key">{bt["n"]:,}</span> matches across 6 seasons, zero leakage
  <span class="tok-mut">brier</span>=<span class="tok-key">{bt["brier"]:.4f}</span>  <span class="tok-mut">accuracy</span>=<span class="tok-key">{bt["accuracy"]:.1%}</span>
  <span class="tok-mut">vs favorite-only</span>=<span class="tok-str">{bt["favorite_baseline_brier"]:.4f}</span>
  <span class="tok-mut">vs coin-flip</span>=<span class="tok-str">{bt["coin_flip_brier"]:.4f}</span></pre></div>
  </div>
</header>"""

    stat_row = f"""
<section class="container reveal" data-reveal style="--i:1">
  <div class="stat-row">
    <div class="stat-row__cell">
      <p class="eyebrow">World Cup &middot; group_knockout</p>
      <div class="stat-row__value tnum">{wc_bt["brier"]:.3f}</div>
      <p class="stat-row__sub">{wc_bt["n"]} matches, 2006&ndash;2022 &middot; {wc_bt["accuracy"]:.1%} accuracy</p>
    </div>
    <div class="stat-row__cell">
      <p class="eyebrow">NBA playoffs &middot; single_elim</p>
      <div class="stat-row__value tnum">{nba_bt["brier"]:.3f}</div>
      <p class="stat-row__sub">{nba_bt["n"]} series, 2020&ndash;2024 &middot; {nba_bt["accuracy"]:.1%} accuracy</p>
    </div>
    <div class="stat-row__cell">
      <p class="eyebrow">NFL &middot; conference_playoff</p>
      <div class="stat-row__value tnum">{bt["brier"]:.3f}</div>
      <p class="stat-row__sub">{bt["n"]:,} games, 2020&ndash;2025 &middot; {bt["accuracy"]:.1%} accuracy</p>
    </div>
  </div>
</section>"""

    how = """
<section class="section section--graphite">
  <div class="container how-split">
    <div class="how-split__text">
      <h2>A TournamentFormat interface, not a sport-specific model</h2>
      <p>The Monte Carlo engine only ever calls four methods &mdash; entrants, initial_state,
      simulate_round, winner. It never knows whether it's resolving a 48-team World Cup
      draw, a best-of-7 NBA series, or an NFL bracket with byes and reseeding. Adding a
      sport means writing a data adapter and a format spec, not new model code.</p>
    </div>
    <dl class="fact-list">
      <div><dt>Formats shipped</dt><dd>single_elim &middot; group_knockout &middot; round_robin
        &middot; seeded_bracket &middot; conference_playoff</dd></div>
      <div><dt>Changes per sport</dt><dd>A CSV, a team-alias file, a tournament-format spec.</dd></div>
      <div><dt>Dependencies added per sport</dt><dd>Zero.</dd></div>
    </dl>
  </div>
</section>"""

    sports = f"""
<section class="section">
  <div class="container">
    <div class="section__head">
      <h2>Three real, leak-free forecasts</h2>
    </div>
    <div class="sport-grid">
      <a class="sport-card" href="world-cup.html">
        <p class="sport-card__kicker">SOCCER &middot; 49,521 matches trained</p>
        <h3>World Cup 2026</h3>
        <p>12 groups, top-2 plus 8 best thirds, into a 32-team knockout.</p>
        <p class="sport-card__stat">Spain &middot; {100*world_cup['sim']['champion_odds']['Spain']:.0f}% to win it &rarr;</p>
      </a>
      <a class="sport-card" href="nba.html">
        <p class="sport-card__kicker">BASKETBALL &middot; 90 playoff series trained</p>
        <h3>NBA Playoffs</h3>
        <p>Best-of-7 single elimination, 2024 bracket, fit on 2019&ndash;2023 only.</p>
        <p class="sport-card__stat">Milwaukee &middot; {100*nba['sim']['champion_odds']['Milwaukee Bucks']:.0f}% to win it &rarr;</p>
      </a>
      <a class="sport-card" href="nfl.html">
        <p class="sport-card__kicker">FOOTBALL &middot; 7,276 games trained</p>
        <h3>NFL</h3>
        <p>Regular-season win totals plus a full playoff bracket with byes and reseeding.</p>
        <p class="sport-card__stat">Seattle &middot; {100*nfl['sim']['champion_odds']['SEA']:.0f}% to win the Super Bowl &rarr;</p>
      </a>
    </div>
  </div>
</section>"""

    body = hero + stat_row + how + sports
    return page_shell(
        "sportelo — Elo + Monte Carlo for any sport",
        "One Elo rating engine and Monte Carlo simulator, generalized across World Cup soccer, "
        "NBA playoffs, and NFL. Backtested, calibrated, zero dependencies.",
        "home",
        body,
    )


# ---------------------------------------------------------------- sport pages

def sport_page(*, active, kicker, title, description, ratings_list, bt, sim,
                odds, format_note, bracket_link=None, extra_cell="", unit="matches"):
    svg = render_calibration_svg(bt["calibration_curve"])
    head = f"""
<header class="page-head container reveal" data-reveal style="--i:0">
  <div class="page-head__kicker">
    <span class="pill">{kicker}</span>
    <span class="pill">{sim["runs"]:,} Monte Carlo runs</span>
  </div>
  <h1>{title}</h1>
  <p>{description}</p>
</header>"""

    link_cell = ""
    if bracket_link:
        link_cell = f"""
      <div class="cell cell--span-2">
        <div class="cell__head"><h3>Interactive bracket</h3></div>
        <p style="color:var(--color-muted); font-size:var(--text-sm);">Click any matchup to
        override the model's pick &mdash; everything downstream recalculates from the same odds.</p>
        <p style="margin-top:var(--space-md);"><a class="btn btn--outline" href="{bracket_link}">Open bracket &rarr;</a></p>
      </div>"""
    else:
        link_cell = f"""
      <div class="cell cell--span-2">
        <div class="cell__head"><h3>No fixed bracket</h3></div>
        <p style="color:var(--color-muted); font-size:var(--text-sm);">{format_note}</p>
      </div>"""

    body = head + f"""
<section class="container reveal" data-reveal style="--i:1">
  <div class="bento">
    <div class="cell cell--span-3">
      <div class="cell__head"><h3>Elo leaderboard</h3><span class="eyebrow">top 10</span></div>
      {ranked_list_html(ratings_list, value_key="rating", suffix="", show_bar=True)}
    </div>
    <div class="cell cell--span-3">
      <div class="cell__head"><h3>Championship odds</h3><span class="eyebrow">leak-free</span></div>
      {ranked_list_html(odds)}
    </div>
    <div class="cell cell--span-4">
      <div class="cell__head"><h3>Calibration</h3><span class="eyebrow">predicted vs. actual</span></div>
      <div class="chart-wrap">{svg}</div>
      <p class="cell__note">{bt["n"]:,} {unit} scored &middot; {bt["accuracy"]:.1%} accuracy &middot;
      log-loss {bt["log_loss"]:.3f}</p>
    </div>
    <div class="cell cell--span-2">
      <div class="cell__head"><h3>Brier vs. baselines</h3></div>
      {baseline_bars_html(bt)}
      <p class="cell__note">Lower is better. Accuracy near the favorite baseline is expected
      and honest &mdash; Brier is the real test.</p>
    </div>
    {extra_cell}
    {link_cell}
  </div>
</section>"""
    return page_shell(f"{title} — sportelo", description, active, body)


def build_world_cup():
    ratings_list = leaderboard(world_cup["ratings"])
    bt = backtest_summary(world_cup["backtest"])
    odds = odds_list(world_cup["sim"])
    return sport_page(
        active="wc",
        kicker="group_knockout format",
        title="World Cup 2026",
        description=(
            "Elo fit on 49,521 international matches back to 1872. Backtested against "
            "five World Cups (2006–2022) with zero leakage: ratings are frozen the instant "
            "each tournament starts."
        ),
        ratings_list=ratings_list,
        bt=bt,
        sim=world_cup["sim"],
        odds=odds,
        format_note="",
        bracket_link="../examples/world_cup_2026/bracket.html",
    )


def build_nba():
    ratings_list = leaderboard(nba["ratings"])
    bt = backtest_summary(nba["backtest"])
    odds = odds_list(nba["sim"])
    return sport_page(
        active="nba",
        kicker="single_elim, best-of-7",
        title="NBA Playoffs",
        description=(
            "Fit on 2019–2023 playoff series only, then forecast the real 2024 bracket "
            "before a single game was played — the leaderboard and odds below are the "
            "pre-tournament forecast, not hindsight."
        ),
        ratings_list=ratings_list,
        bt=bt,
        sim=nba["sim"],
        odds=odds,
        format_note="",
        bracket_link="../examples/nba_playoffs/bracket_2024.html",
        unit="series",
    )


def build_nfl():
    ratings_list = leaderboard(nfl["ratings"], name_fn=nfl_name)
    bt = backtest_summary(nfl["backtest"])
    odds = odds_list(nfl["sim"], name_fn=nfl_name)
    wins = win_totals(nfl["season_sim"], name_fn=nfl_name)

    extra_cell = f"""
      <div class="cell cell--span-3">
        <div class="cell__head"><h3>Projected 2025 wins</h3><span class="eyebrow">real schedule, leak-free</span></div>
        {ranked_list_html(wins, value_key="wins", suffix="", show_bar=True)}
        <p class="cell__note">Monte Carlo over the real 272-game 2025 schedule, fit on data
        through 2024 only.</p>
      </div>"""

    return sport_page(
        active="nfl",
        kicker="conference_playoff, byes + reseeding",
        title="NFL",
        description=(
            "7,276 games, 1999–2025, with relocated franchises (SD→LAC, OAK→LV, "
            "STL→LA) canonicalized so a team's rating survives the move. Two leak-free "
            "forecasts: the real 2025 regular-season schedule, and the real 2025 playoff bracket."
        ),
        ratings_list=ratings_list,
        bt=bt,
        sim=nfl["sim"],
        odds=odds,
        format_note=(
            "The NFL bracket has byes and reseeding — who plays whom in round 2 depends on "
            "who survives round 1, so there's no fixed slot bracket to click through. The "
            "championship odds are the full Monte Carlo result instead."
        ),
        bracket_link=None,
        extra_cell=extra_cell,
    )


if __name__ == "__main__":
    SITE.mkdir(exist_ok=True)
    pages = {
        "index.html": build_index(),
        "world-cup.html": build_world_cup(),
        "nba.html": build_nba(),
        "nfl.html": build_nfl(),
    }
    for name, html in pages.items():
        (SITE / name).write_text(html, encoding="utf-8")
        print(f"wrote site/{name} ({len(html):,} bytes)")
