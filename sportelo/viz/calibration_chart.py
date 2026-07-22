"""Renders a calibration (reliability) diagram as inline SVG, plus the
Brier/log-loss/accuracy summary, as a standalone HTML report. Pure
stdlib: no matplotlib, no charting library, so `sportelo backtest` never
needs anything beyond the base install to produce its headline visual.
"""

_COLORS = {
    "bg": "#171a21", "grid": "#2a2f3a", "diag": "#3a4152",
    "text": "#e8eaed", "dim": "#8b93a1", "point": "#4f8cff",
}


def render_calibration_svg(curve, width=560, height=420, margin=60):
    plot_w, plot_h = width - 2 * margin, height - 2 * margin

    def X(p):
        return margin + p * plot_w

    def Y(p):
        return height - margin - p * plot_h

    c = _COLORS
    parts = [f'<svg viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg">']
    parts.append(f'<rect x="0" y="0" width="{width}" height="{height}" fill="{c["bg"]}" rx="10"/>')
    parts.append(f'<line x1="{X(0):.1f}" y1="{Y(0):.1f}" x2="{X(1):.1f}" y2="{Y(0):.1f}" stroke="{c["grid"]}"/>')
    parts.append(f'<line x1="{X(0):.1f}" y1="{Y(0):.1f}" x2="{X(0):.1f}" y2="{Y(1):.1f}" stroke="{c["grid"]}"/>')
    parts.append(
        f'<line x1="{X(0):.1f}" y1="{Y(0):.1f}" x2="{X(1):.1f}" y2="{Y(1):.1f}" '
        f'stroke="{c["diag"]}" stroke-dasharray="4 4"/>'
    )
    for t in (0, 0.2, 0.4, 0.6, 0.8, 1.0):
        parts.append(
            f'<text x="{X(t):.1f}" y="{Y(0) + 18:.1f}" fill="{c["dim"]}" font-size="11" '
            f'text-anchor="middle" font-family="sans-serif">{int(t * 100)}%</text>'
        )
        parts.append(
            f'<text x="{X(0) - 10:.1f}" y="{Y(t) + 4:.1f}" fill="{c["dim"]}" font-size="11" '
            f'text-anchor="end" font-family="sans-serif">{int(t * 100)}%</text>'
        )
    parts.append(
        f'<text x="{width / 2:.1f}" y="{height - 14}" fill="{c["text"]}" font-size="12" '
        f'text-anchor="middle" font-family="sans-serif">predicted probability</text>'
    )
    parts.append(
        f'<text x="16" y="{height / 2:.1f}" fill="{c["text"]}" font-size="12" text-anchor="middle" '
        f'font-family="sans-serif" transform="rotate(-90 16 {height / 2:.1f})">actual frequency</text>'
    )

    if curve:
        max_n = max(point["n"] for point in curve)
        pts = " ".join(f'{X(pt["predicted"]):.1f},{Y(pt["actual"]):.1f}' for pt in curve)
        parts.append(f'<polyline points="{pts}" fill="none" stroke="{c["point"]}" stroke-width="2"/>')
        for pt in curve:
            r = 4 + 8 * (pt["n"] / max_n) ** 0.5
            parts.append(
                f'<circle cx="{X(pt["predicted"]):.1f}" cy="{Y(pt["actual"]):.1f}" r="{r:.1f}" '
                f'fill="{c["point"]}" fill-opacity="0.85"/>'
            )

    parts.append("</svg>")
    return "\n".join(parts)


_PAGE_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>__TITLE__</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  :root { color-scheme: light dark; }
  body { margin: 0; padding: 2rem 1rem 3rem; background: #0f1115; color: #e8eaed;
    font: 15px/1.5 -apple-system, Segoe UI, Roboto, sans-serif; }
  h1 { text-align: center; font-size: 1.4rem; margin: 0 0 .25rem; }
  p.sub { text-align: center; color: #8b93a1; margin: 0 0 2rem; font-size: .9rem; }
  .wrap { max-width: 640px; margin: 0 auto; }
  .chart { display: flex; justify-content: center; margin-bottom: 1.5rem; }
  table { width: 100%; border-collapse: collapse; margin-bottom: 2rem; }
  th, td { padding: .5rem .75rem; text-align: right; border-bottom: 1px solid #2a2f3a; font-variant-numeric: tabular-nums; }
  th:first-child, td:first-child { text-align: left; }
  th { color: #8b93a1; font-weight: 500; font-size: .8rem; text-transform: uppercase; letter-spacing: .04em; }
  .note { color: #8b93a1; font-size: .85rem; }
  footer { text-align: center; color: #8b93a1; font-size: .75rem; margin-top: 3rem; }
</style>
</head>
<body>
<div class="wrap">
  <h1>__TITLE__</h1>
  <p class="sub">Predicted probability vs. observed frequency, bucketed by decile</p>
  <div class="chart">__SVG__</div>
  <table>
    <tr><th>Metric</th><th>Model</th><th>Favorite-only baseline</th><th>Coin-flip baseline</th></tr>
    <tr><td>Brier score (lower is better)</td><td>__BRIER__</td><td>__FAV_BRIER__</td><td>__COIN_BRIER__</td></tr>
    <tr><td>Log loss</td><td>__LOGLOSS__</td><td>&mdash;</td><td>&mdash;</td></tr>
    <tr><td>Accuracy</td><td>__ACC__</td><td>&mdash;</td><td>&mdash;</td></tr>
    <tr><td>Matches scored</td><td>__N__</td><td>&mdash;</td><td>&mdash;</td></tr>
  </table>
  <p class="note">Accuracy roughly matching the favorite-only baseline is expected and
    honest: both pick the stronger side on lopsided games. The Brier score against that
    baseline is the real test of whether the model's probabilities are adding anything.
    If the calibration curve above tracks the dashed diagonal, the model isn't over- or
    under-confident: when it says 70%, that side wins about 70% of the time.</p>
</div>
<footer>Generated by sportelo</footer>
</body>
</html>
"""


def render_report_html(report, title="Backtest Report"):
    """`report` is a sportelo.core.calibration.BacktestReport."""
    svg = render_calibration_svg(report.calibration_curve())
    html = (
        _PAGE_TEMPLATE.replace("__TITLE__", title)
        .replace("__SVG__", svg)
        .replace("__BRIER__", f"{report.brier():.4f}")
        .replace("__FAV_BRIER__", f"{report.favorite_baseline_brier():.4f}")
        .replace("__COIN_BRIER__", f"{report.coin_flip_brier():.4f}")
        .replace("__LOGLOSS__", f"{report.log_loss():.4f}")
        .replace("__ACC__", f"{report.accuracy():.1%}")
        .replace("__N__", str(report.n))
    )
    return html
