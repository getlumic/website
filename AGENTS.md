<!-- Canonical instructions for ANY AI agent. CLAUDE.md beside it is a one-line `@AGENTS.md` stub — edit THIS file, never that one. -->

# website — lumic marketing site

Source for [get-lumic.com](https://get-lumic.com) — "AI that works with your systems and
keeps working." Static site served from `public/`, deployed on
Cloudflare Workers.

## Global / lumic doctrine
This repo is part of lumic — read `~/projects/playbook/AGENTS.md` first (auto-imported for Claude via the partner's global file; other agents read it directly).

Public copy is **operator-formal** ("Built by operators"), never casual-conversational —
`01-brand.md`. Brand assets are canonical in the playbook's `brand/` directory; the
favicon, wordmark, and OG image here derive from those, so change the playbook first.
Marketing message and channel doctrine: `11-marketing.md`.

## Layout
- `public/` — the deployed site: `index.html`, `favicon.svg`, `wordmark.svg`,
  `og-image.png`, `apple-touch-icon.png`, `img/`, `christian/` + `christian.vcf`
  (contact card).
- `scripts/` — `build_og_image.py` + `og-template.html`, which regenerate `og-image.png`.
- `wrangler.jsonc` — Cloudflare Workers config.

## Deploy
Preview first (`npx wrangler versions upload --preview-alias <name>`), then these release gates on the preview, then deploy:
```
py -3.11 scripts/qa.py <preview-url>
node ~/claude-config/skills/taste-audit/scripts/audit.mjs <preview-url> pages.txt 1440 out.json --lumic
node ~/claude-config/skills/fix-layout-shift/scripts/shifts.mjs run <preview-url> pages.txt release --scroll --fail-over 0.1
npx wrangler deploy
```
Every `versions upload` and `deploy` adds `--compatibility-flags fetch_redirect_error` (LO-43, 2026-12-03). It stays out of `wrangler.jsonc` because local wrangler 4.170 does not know it. Every `env.ASSETS.fetch` in `src/worker.js` passes `redirect: "manual"`, because the worker turns asset 307/302 into 301 itself.

`pages.txt` is the sitemap paths, one per line. A shift gate failure is fixed at its cause; never hide, fade or delay content to mask it.

Known exceptions to `--fail-over 0.1` (Chief Executive, 2026-12-02), until the woff2 files are self-hosted and preloaded (Board item `s-site-fonts-download`): `/services/` at 390 (0.145) and `/systems/sage-intacct/` at 1440 (0.192), each a heading that fits its line in one font and not the other. Any other page over 0.1, or either known page getting worse, blocks the release (TASTE rule 69).

## Fonts and layout shift
- Web fonts are self-hosted in `public/fonts/` (Instrument Sans variable and Instrument Serif italic, latin and latin-ext, SIL OFL 1.1 with the license files beside them; hashed names, a year immutable via `src/worker.js`). `@font-face` (Instrument Sans `font-display: optional`, Instrument Serif `swap`; LO-45, 2026-12-03) is in `site.css` and inline in `404.html` and `privacy/index.html`; every page preloads the two latin files (`FONTS_LINKS` in `scripts/build_pages.py`). No Google Fonts request on any page. A font update means new files with a new hash in all four places. Metric-matched fallbacks (`Instrument Sans Fallback`, `Instrument Serif Fallback`, top of `site.css`, also inline in `404.html` and `privacy/index.html`) keep the swap from moving text. Their values were measured in Chrome against the real fonts; re-measure if the fonts or weights change.
- Do not size text boxes in `ch`: `ch` follows the loaded font, so a `ch` width grows about 17% when Instrument Sans replaces Arial and the text re-wraps. Use `em` (Instrument Sans zero: 400 = .666em, 500 = .671em).
