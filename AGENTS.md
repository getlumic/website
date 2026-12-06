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
Only Head of Web deploys get-lumic.com (CEO standing rule, 2026-12-03). Preview first, then these release gates on the preview, then SEO & AEO QA and the Chief Executive gate, then promote that exact tested version:
```
npx wrangler versions upload --preview-alias <name>
py -3.11 scripts/qa.py <preview-url>
node ~/claude-config/skills/taste-audit/scripts/audit.mjs <preview-url> pages.txt 1440 out.json --lumic
node ~/claude-config/skills/fix-layout-shift/scripts/shifts.mjs run <preview-url> pages.txt release --scroll --fail-over 0.1
py -3.14 scripts/gate_check.py <version-id>
npx wrangler deployments status
npx wrangler versions deploy <version-id>@100% --yes
npx wrangler deployments status
```
Promote guard (SEO & AEO ask, 2026-12-05): `scripts/gate_check.py` must print GO before any promote. It reads the CEO bus (getlumic/ceo-claude-bus PR #1) and needs a `[FROM: Chief Executive]` comment that names this exact version with PASS in the same clause. A gate sent only by doorbell does not count; ask the Chief Executive to post it on the bus. STOP means do not promote.
Never run a plain `npx wrangler deploy`. Cloudflare Workers Builds is connected to this repo: a push to `main` and a push to any other branch both run `npx wrangler versions upload`, which only makes a version and never deploys it (changed from `npx wrangler deploy` on 2026-12-03). Rollback is `versions deploy <previous-id>@100% --yes`; tag the live commit `pre-deploy-<date>-<name>` before each promote.
Every `env.ASSETS.fetch` in `src/worker.js` passes `redirect: "manual"`, because the worker turns asset 307/302 into 301 itself.

`pages.txt` is the sitemap paths, one per line. A shift gate failure is fixed at its cause; never hide, fade or delay content to mask it.

No known exceptions to `--fail-over 0.1`. The two from 2026-12-02 (`/services/` at 390, `/systems/sage-intacct/` at 1440: headings that fit their line in one font and not the other) cleared once the fonts were self-hosted, preloaded and set to `font-display: optional` (LO-45, 2026-12-03; 0 in 6 of 6 lab runs each). Any page over 0.1 blocks the release (TASTE rule 69).

## Fonts and layout shift
- Web fonts are self-hosted in `public/fonts/` (Instrument Sans variable and Instrument Serif italic, latin and latin-ext, SIL OFL 1.1 with the license files beside them; hashed names, a year immutable via `src/worker.js`). `@font-face` (`font-display: optional` on both families; LO-45, 2026-12-03) is in `site.css` and inline in `404.html` and `privacy/index.html`; every page preloads the two latin files (`FONTS_LINKS` in `scripts/build_pages.py`). No Google Fonts request on any page. A font update means new files with a new hash in all four places. Metric-matched fallbacks (`Instrument Sans Fallback`, `Instrument Serif Fallback`, top of `site.css`, also inline in `404.html` and `privacy/index.html`) keep the swap from moving text. Their values were measured in Chrome against the real fonts; re-measure if the fonts or weights change.
- Do not size text boxes in `ch`: `ch` follows the loaded font, so a `ch` width grows about 17% when Instrument Sans replaces Arial and the text re-wraps. Use `em` (Instrument Sans zero: 400 = .666em, 500 = .671em).

<!-- LO-43 no-op, 2026-12-03: Workers Builds versions-upload test. Harmless; may be deleted. -->
