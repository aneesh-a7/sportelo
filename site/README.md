# sportelo site

A four-page static showcase: a landing page plus one dashboard per sport
(World Cup, NBA, NFL). Vanilla HTML/CSS/JS, no build step, no framework, no
CDN scripts beyond the Google Fonts link — same stdlib-only discipline as
the rest of the repo.

Every number on these pages is read from real, already-generated CLI output
(`examples/*/ratings.json`, `backtest.json`, and simulation JSON) — nothing
is hand-typed or invented. `build_site.py` is the only thing that writes
the HTML.

## Regenerate

Run each example's `fit` / `backtest` / `simulate` commands first (see each
`examples/*/README.md`) so the JSON artifacts exist, then:

```bash
python site/build_site.py
```

This overwrites `index.html`, `world-cup.html`, `nba.html`, and `nfl.html`
in place. `css/` and `js/` are hand-written and untouched by the build.

## View locally

Open `index.html` directly, or serve the directory (`python -m http.server`
from `site/`) so the interactive-bracket links to `../examples/*/bracket*.html`
resolve.

## Design

Built with [Hallmark](https://github.com/nutlope/hallmark) (Cobalt theme,
modern-minimal genre): Stat-Led macrostructure on the landing page, Bento
Grid on the sport pages, N1b nav, Ft2 footer. Tokens live in `css/tokens.css`.
