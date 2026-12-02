# Design: get-lumic.com (Serene Mist)

The design system for the site. Every page and every bot reads this before it changes a page. This file is the rule: change it on purpose, in the same commit as the CSS. Tokens live at the top of `public/site.css` (`:root`). Colour values are copied from playbook `brand/serene-mist/tokens.css` (spec and every contrast ratio: playbook `brand/serene-mist.md`); never invent a second set here. Shared rules: playbook `brain/TASTE.md` (rules 1 to 60 apply; this file only adds site detail).

## Character
Calm, premium, high tech, not busy. Light only. White pages, deep slate-indigo ink, one flat action colour, and the Serene Mist mesh as the one soft field per screen. Left-aligned text. The product (films, real dashboards with sample data) is the imagery. Christian, in his words: "simple clean, don't overdo it"; "high tech yet calm, premium, exciting, not overwhelming".

## Tokens (summary; values in `public/site.css`)
- **Palette (Serene Mist):** `--mist-blue` #B9D8FF, `--mist-lavender` #D8C5FF, `--mist-mint` #D8F8E7, `--mist-gray` #E6E9F0. Surfaces and fills only: never text, data, a focus ring or a border that carries meaning. `--paper`/`--surface` #FFFFFF, `--paper-soft` (`--surface-2`) #F2F4F8, `--wash` #E3EFFF, `--wash-strong` #CEE4FF, `--hairline` #D3D8E6 (decorative rules), `--hairline-soft` = `--mist-gray`.
- **Text:** `--ink` #34365A (headings and body, 11.53:1 on white, 7.33:1 at the worst point of the mesh), `--ink-muted` #4E5078 (secondary text, captions, labels, 4.87:1 at the worst point of the mesh). No other text colour.
- **Action:** `--cta` #44489A (primary button fill, links, focus ring, step numbers), white label 7.96:1. Hover `--cta-hover` #373B84, pressed `--cta-active` #2E326F. Links `--link` / `--link-hover`. `--border-strong` #4E5078 for control outlines (secondary button, input, chevrons).
- **Mesh:** `--mesh`, the four swatches at 0.40 alpha or less over cool gray (`--mesh-stop-max-alpha`). Used once on the whole site: a quiet field behind the film side of the home hero, faded to paper on the left and at the bottom, so no text sits on it. Inner pages, stacked heroes under 1060px and phones have no mesh (flat paper). Never behind body copy or data, never animated, never on a button or text fill. When in doubt, less mesh and more indigo (premium bar, `brand/serene-mist.md` section 10, TASTE rule 61).
- **Logo:** unchanged artwork. The wordmark's orb stays the old indigo (`--logo-dot` #5e5ce6) with its static glow; it no longer pulses.
- **Type:** Instrument Sans 400/500/600 for everything; Instrument Serif italic 400 only inside headings (TASTE rule 27 exception). Scale tokens: `--text-display` 42-72, `--text-h1` 38-60, `--text-h2` 30-48, `--text-h3` 24-32, `--text-h4` 21-26, `--text-title` 18, `--text-lead` 17-19, `--text-body` 16, `--text-sm` 15, `--text-xs` 14, `--text-micro` 13. Headings 500 weight, -0.02em below 48px and up to -0.035em above; text untracked. Nothing under 13px, no uppercase labels.
- **Space:** 4px scale (`--space-1` 4 ... `--space-24` 96). Sections `--space-section` clamp(64px,7vw,96px) (56px on phones); `.band` half that; `.tight`, `.snug`, `.flush`, `.tight-b`, `.short-b` for sections that follow on. No inline `style=` anywhere.
- **Radius:** one scale from the premium bar: `--radius-control` 8px (buttons, chips, inputs, focus) and `--radius-card` 12px (cards, films, contact card, wells). Circles stay round (avatars, step numbers, icon buttons). The older names (`--r-sm`, `--r-md`, `--r-card`, `--r-panel`, `--r-pill`) point at these two.
- **Elevation:** a border or a shadow, never both, except the two floating surfaces (the films and the contact card: hairline plus `--lift-lg`, one layer, ink-tinted, blur 24px). The Sound button takes `--lift-lg`. No glass: the nav is solid paper with a hairline, the lightbox scrim is flat.
- **Motion:** `--ease-out` for arrivals and hovers, `--ease-in-out` for things that move on screen; 150 / 200 / 250ms, the lightbox 250ms. Buttons: colour plus a 1px lift on hover, `scale(.96)` when pressed. Reveal only on section heads (8px, 250ms), content visible without scripting. Nothing loops.
- **z-index:** `--z-base` 1, `--z-raise` 2, `--z-nav` 50, `--z-skip` 100.

## Where the action colour goes
The primary button, text links, the focus ring, numbers of a real sequence (the four steps, How to start, method steps) and the icon on a film chip. Nowhere else: not bullets, ticks, table values, labels, chip dots or card borders. Under about 5% of a screen.

## The serif accent
One italic phrase in the heading's own colour (`--ink`), same size as the heading. Allowed in every h1, the contact card heading, the founder tagline, pull quotes, and one more h2 per page. Never in a paragraph, a label or chrome.

## Components
- **Button:** primary = `--cta` fill, white label; secondary = white with a 1px `--border-strong` outline, `--wash` on hover. 8px radius, 48px tall (44 in the nav). One primary per view.
- **Row list** (`.pgrid.rows`): title left third, sentence, meta, bullets and link right; one hairline between rows. The default for services, prices and any repeated set. A card grid (`.pgrid`) at most once per page, for truly parallel items, with no numbers over the cards.
- **Well** (`.keep`): flat `--surface-2`, no border, `--r-panel`; a plain ruled list inside it, never a card.
- **Table** (`.dt`, `.alts`): sentence-case head in `--ink-muted` 13px, a `--border-strong` rule under the head, hairline rows, tabular numbers, no fills. On phones each row stacks with its column name above each cell.
- **Chip:** 1px hairline, 8px radius, no shadow, no dot.
- **Links lists** (`ul.links`): plain links, no arrows, two columns on wide screens.
- **Footer:** three labelled columns (What lumic builds, Industries and places, lumic), then the legal row. The link list itself lives in `scripts/pages.json`; the grouping in `scripts/build_pages.py` `FOOTER_GROUPS`.

## Do
- Open a section with its heading; no label line above it.
- Show the real product: film frames and dashboard screens with sample data, captioned below.
- Keep body text at 16px and a 45-75ch measure; balance headings.
- Put every value in a token; no colour literal below the token block.
- Theme browser surfaces: selection (`--wash-strong`), caret and accent colour (`--cta`), focus ring, underline offset.

## Don't
- Any gradient other than `--mesh`; gradient text, gradient buttons, glow shadows.
- Mist colours as text, data or a meaningful border; mint used to mean "good" (status colours keep their meaning and always come with text or a glyph).
- Kickers, eyebrows, tracked caps, numbered cards whose order means nothing.
- Arrow glyphs glued to link text; stacks of arrow links.
- Strikethrough "old way / new way" tables.
- A card inside a card; a shadow on a resting card.
- Pulsing dots, travelling lights, spinning rings, any looping animation.
- Stock photos, AI illustration, abstract 3D, dark sections.
- New colours, new fonts, or a change to the logo artwork.

## Process
A site change ships through Head of Web's loop: build, preview, `scripts/qa.py` at 1440/1024/768/390/360, SEO Scout QA, then deploy. A redesign also needs the `taste-audit` skill, a separate reviewer (P1 and P2 fixed, at least 4 of 5) and Christian's own-words yes before it goes live. URLs, canonicals, schema, NAP, `llms.txt` and `robots.txt` never change as a side effect of a design change.
