"""Writes public/roi-calculator/index.html: the ROI calculator preview (R3-5).

Hand-built page, NOT in pages.json, the sitemap, llms files, schema or index.md. noindex until Christian's go-live words.
Nav, footer, fonts and the contact block come from scripts/build_pages.py so the chrome matches the site.
Usage: python scripts/build_roi_page.py
"""
import html
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_pages as bp  # noqa: E402  (importing it writes nothing; main() is guarded)

PATH = "/roi-calculator/"
TITLE = "ROI calculator: hours and dollars saved by automating manual work | lumic"
DESC = ("Count the hours, people and costs on your side, then see what automating the work would save each year. "
        "The formulas are all on the page, and it's an estimate rather than a quote.")

ERR_ICON = ('<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
            'stroke-linejoin="round" aria-hidden="true"><circle cx="8" cy="8" r="6.2"/><path d="M8 4.8v3.6M8 11.1v.1"/></svg>')

# id, label, hint, prefix, suffix, placeholder, required
FIELDS = [
    ("hours", "How many hours does one person spend on this each week?", "Count a typical week.", "", "hrs", "", True),
    ("people", "How many people do it?", "Use a decimal for part-time, such as 0.5.", "", "", "", True),
    ("cost", "What does an hour of their time cost, with benefits and overhead?", "A fully loaded rate, not just pay.", "$", "/hr", "", True),
    ("rework", "What share of the work gets redone?", "Leave blank to count it as 0.", "", "%", "", False),
    ("share", "What share could be automated?", "Only this share counts toward savings.", "", "%", "", True),
    ("build", "What would a build cost, one time?", "Your own figure, since a proposal sets the real cost.", "$", "", "", False),
    ("run", "What would it cost to run each month?", "Optional, and it comes off the savings.", "$", "/mo", "", False),
    ("weeks", "How many weeks a year do they work?", "48 allows for time off, so change it if yours differs.", "", "wks", "48", True),
]


def field(f):
    i, label, hint, pre, suf, ph, req = f
    pre_h = f'<span class="roi-aff roi-pre" aria-hidden="true">{pre}</span>' if pre else ""
    suf_h = f'<span class="roi-aff roi-suf" aria-hidden="true">{suf}</span>' if suf else ""
    r = ' aria-required="true"' if req else ""
    r += f' value="{ph}"' if ph else ""
    return f'''      <div class="roi-field">
        <label for="roi-{i}">{html.escape(label)}</label>
        <div class="roi-ctl" id="roi-{i}-ctl">{pre_h}<input id="roi-{i}" name="{i}" type="text" inputmode="decimal" autocomplete="off" spellcheck="false" aria-describedby="roi-{i}-hint roi-{i}-err"{r}>{suf_h}</div>
        <p class="roi-hint" id="roi-{i}-hint">{html.escape(hint)}</p>
        <p class="roi-err" id="roi-{i}-err"></p>
      </div>'''


# key, step, calculation, kind ("" | "tot")
ROWS = [
    ("manual", "Manual hours per week", "Hours per person × people", ""),
    ("rework", "Rework hours per week", "Manual hours × rework rate", ""),
    ("now", "Hours per week now", "Manual hours + rework hours", ""),
    ("saved-wk", "Hours saved per week", "Hours per week now × share automated", ""),
    ("saved-yr", "Hours saved per year", "Hours saved per week × working weeks", "tot"),
    ("gross", "Savings per year", "Hours saved per year × loaded hourly cost", ""),
    ("runyr", "Running cost per year", "Monthly running cost × 12", ""),
    ("net", "Net savings per year", "Savings per year − running cost per year", "tot"),
    ("buildrow", "Build cost, one time", "The figure you entered", ""),
    ("payback", "Payback", "Build cost ÷ (net savings per year ÷ 12)", "tot"),
]
HALF = [
    ("net-half", "Net savings per year", "Savings per year ÷ 2 − running cost per year"),
    ("payback-half", "Payback", "Build cost ÷ (net savings, cautious case ÷ 12)"),
]


def row(key, step, calc, kind):
    cls = f' class="{kind}"' if kind else ""
    return (f'          <tr{cls}><th scope="row">{step}<span class="calc-m">{calc}</span></th>'
            f'<td class="calc">{calc}</td><td class="v" data-k="{key}" data-empty>Not yet</td></tr>')


def build():
    fields = "\n".join(field(f) for f in FIELDS)
    rows = "\n".join(row(*r) for r in ROWS)
    half = "\n".join(row(k, s, c, "") for k, s, c in HALF)
    body = f'''<!-- ============ HERO ============ -->
<section class="hero page-hero" id="top">
  <div class="wrap hero-grid solo">
    <div>
      <nav class="crumbs" aria-label="Breadcrumb"><ol><li><a href="/">Home</a></li><li aria-current="page">ROI calculator</li></ol></nav>
      <h1>The ROI of automating a job, <em class="s">with the arithmetic showing.</em></h1>
      <p class="lead">Enter your own numbers. The page shows hours and dollars saved per year and the months a build takes to pay back, with every formula on the page. It runs in your browser, and nothing you type is sent anywhere.</p>
    </div>
  </div>
</section>

<div class="roi">
<!-- ============ INPUTS ============ -->
<section class="roi-sec" id="inputs" aria-labelledby="inputs-h">
  <div class="wrap">
    <div class="roi-card">
      <div class="roi-head">
        <h2 id="inputs-h">Your numbers</h2>
        <a class="roi-jump" href="#estimate">Go to your estimate</a>
      </div>
      <p class="roi-sub">Put in what your team does by hand today. Amounts are in US dollars, and the estimate follows as you type.</p>
      
      <form class="roi-form" id="roi-form" novalidate>
        <div class="roi-grid">
{fields}
        </div>
        <div class="roi-act">
          <button class="roi-btn" type="button" id="roi-example" aria-describedby="roi-note">Use example numbers</button>
          <button class="roi-btn" type="button" id="roi-clear">Clear all</button>
          <p class="roi-note" id="roi-note">The example is 10 hours a week each for 3 people at $45 an hour, with 10% rework, half of it automated, a $20,000 build and $500 a month to run. These are made-up figures to show the math. They aren't a lumic price or a benchmark.</p>
        </div>
      </form>
    </div>
  </div>
</section>

<!-- ============ ESTIMATE ============ -->
<section class="roi-sec" id="estimate" aria-labelledby="estimate-h">
  <div class="wrap">
    <div class="roi-card">
      <div class="roi-head">
        <h2 id="estimate-h">Your estimate</h2>
        <span class="roi-chip"><span aria-hidden="true">≈</span> Estimate only</span>
      </div>
      <p class="roi-sum" id="roi-sum" role="status" aria-atomic="true">Fill in the numbers above and your estimate shows up here.</p>
      <div class="roi-tablewrap">
        <table class="roi-table" aria-labelledby="table-h">
          <caption id="table-h">The arithmetic, using your numbers</caption>
          <colgroup><col class="col-step"><col class="col-calc"><col class="col-val"></colgroup>
          <thead><tr><th scope="col">Step</th><th scope="col" class="calc">Calculation</th><th scope="col" class="v">Result</th></tr></thead>
          <tbody>
{rows}
          </tbody>
          <tbody>
          <tr class="grp"><th scope="colgroup" colspan="3">Cautious case: only half of the automatable share works out</th></tr>
{half}
          </tbody>
        </table>
      </div>
      <p class="roi-disc">That's an estimate, not a quote. It's built only from the numbers you typed in, and it doesn't promise any savings. For real scope and cost you'd want a written proposal.</p>
    </div>
  </div>
</section>

<!-- ============ HOW IT IS BUILT ============ -->
<section class="roi-sec" id="how" aria-labelledby="how-h" style="padding-bottom:clamp(40px,5vw,72px)">
  <div class="wrap">
    <h2 id="how-h">How the estimate is built</h2>
    <div class="roi-how" style="margin-top:var(--s-6)">
      <div class="col">
        <h3>The steps</h3>
        <ol>
          <li>Manual hours per week = hours per person × people.</li>
          <li>Rework hours per week = manual hours × rework rate. A redo takes as long as the original pass.</li>
          <li>Hours per week now = manual hours + rework hours.</li>
          <li>Hours saved per week = hours per week now × the share that can be automated.</li>
          <li>Hours saved per year = hours saved per week × working weeks.</li>
          <li>Savings per year = hours saved per year × loaded hourly cost.</li>
          <li>Net savings per year = savings per year − (monthly running cost × 12).</li>
          <li>Payback in months = build cost ÷ (net savings per year ÷ 12).</li>
        </ol>
        <p class="roi-sub">Hours show rounded, but the math keeps the decimals.</p>
      </div>
      <div class="col">
        <h3>Why it leans cautious</h3>
        <ul>
          <li>Only the share you say can be automated counts.</li>
          <li>Working weeks start at 48, not 52.</li>
          <li>Running cost comes off the savings.</li>
          <li>The cautious case halves the automatable share, so you can see how much the answer depends on it.</li>
          <li>No growth, no raises and no discounting.</li>
        </ul>
        <h3>What it does not cover</h3>
        <ul>
          <li>Savings are assumed to start the day the automation goes live. Real projects take time to settle.</li>
          <li>Freed hours are valued at the loaded hourly cost, whether they become overtime saved, a hire avoided or time spent on other work. Only you know which.</li>
          <li>Faster closes, fewer late fees and better data are real, and they are not priced here.</li>
        </ul>
      </div>
    </div>
  </div>
</section>
</div>'''
    doc = f'''<!DOCTYPE html>
<!-- get-lumic.com: written by scripts/build_roi_page.py. Edit that script, roi.css and roi.js, not this file. NOINDEX PREVIEW (R3-5): remove the noindex meta and the worker header only on Christian's go-live words. -->
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>{html.escape(TITLE)}</title>
<meta name="description" content="{html.escape(DESC)}">
<link rel="canonical" href="{bp.SITE}{PATH}">
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="icon" type="image/svg+xml" href="/favicon.svg">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta name="theme-color" content="#ffffff">
{bp.FONTS_LINKS}
<link rel="stylesheet" href="/site.css">
<link rel="stylesheet" href="/roi-calculator/roi.css">
</head>
<body>
<a class="skip" href="#main">Skip to content</a>

{bp.nav(PATH)}

<main id="main">
{body}

{bp.CONTACT}
</main>

{bp.footer()}

<script>window.ROI_ERR_ICON={ERR_ICON!r};</script>
<script src="/site.js"></script>
<script src="/roi-calculator/roi.js" defer></script>
</body>
</html>
'''
    out = bp.PUB / PATH.strip("/") / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    io.open(out, "w", encoding="utf-8", newline="\n").write(doc)
    return out


if __name__ == "__main__":
    print("wrote", build().relative_to(bp.ROOT))
