"""Build the inner pages of get-lumic.com from scripts/pages.json and src/pages/.

For each page in pages.json: stamps the shared head (title, meta, canonical, Open Graph, JSON-LD), header, breadcrumb,
contact block and footer around src/pages/<id>.html and writes public/<path>/index.html. Extra JSON-LD nodes for a
page come from src/pages/<id>.jsonld (a JSON list; the string "@AREA" becomes the area served). A page's own questions
come from its pages.json "faq" list: {{page_faq}} shows them and the same list writes the page's FAQPage.

Also, in place:
- public/index.html: the header, footer and the four engagement options, systems and FAQ between their markers.
- Every "<n> live dashboards" (home, the pages, llms.txt): the count from scripts/dashboard_count.py, as a word. The rest of the home
  page stays hand-edited.
- public/sitemap.xml: home, every page, privacy; lastmod is each source file's last commit date (today if uncommitted).
  The same date is the dateModified of each page's WebPage (and Article) node, and of home's WebPage node.
- src/worker.js: the list of paths that have a markdown copy (between the md-pages markers).

Run it after any change to a page, the nav, the footer or the FAQ, then build_markdown.py:

    py -3.11 scripts/build_pages.py && py -3.11 scripts/build_markdown.py
"""
import datetime, hashlib, html, io, json, re, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PUB, SRC = ROOT / "public", ROOT / "src" / "pages"
SITE = "https://get-lumic.com"
CFG = json.loads(io.open(ROOT / "scripts" / "pages.json", encoding="utf-8").read())
# Expand the same terms in page text, FAQ answers, metadata and the service offers.
def shared_copy(text):
    for key, value in CFG["shared_copy"].items():
        text = text.replace("{{" + key + "}}", value)
    return text


def expand_copy(value):
    if isinstance(value, str):
        return shared_copy(value)
    if isinstance(value, list):
        return [expand_copy(v) for v in value]
    if isinstance(value, dict):
        return {k: expand_copy(v) for k, v in value.items()}
    return value


CFG = expand_copy(CFG)
SYSTEMS = [name for group in CFG["systems"].values() for name in group]
PAYROLL = CFG["systems"]["Payroll & HR"]
SYSTEM_LINKS = {
    "QuickBooks Online": "quickbooks", "QuickBooks Desktop": "quickbooks", "Sage 100": "sage-100",
    "Sage Intacct": "sage-intacct", "NetSuite": "netsuite", "Acumatica": "acumatica",
    "Microsoft Dynamics 365 Business Central": "business-central", "Xero": "xero",
}
assert len(set(SYSTEMS)) == len(SYSTEMS)


def system_items(names):
    items = []
    for name in names:
        label = html.escape(name)
        if name in SYSTEM_LINKS:
            label = f'<a href="/systems/{SYSTEM_LINKS[name]}/">{label}</a>'
        items.append(f"<li>{label}</li>")
    return "".join(items)


def system_rows():
    return "\n".join(
        f'      <div><dt>{html.escape(label)}</dt><dd><ul>{system_items(tools)}</ul></dd></div>'
        for label, tools in CFG["systems"].items()
    )


import sys; sys.path.insert(0, str(ROOT / "scripts"))
import dashboard_count  # the live dashboard count, counted from the code (scripts/dashboard_count.py)
_DASH = re.compile(r"\b(" + "|".join(sorted(dashboard_count.NUMBER_WORDS, key=len, reverse=True)) + r")( live dashboards)\b", re.I)


def dashboards(text):
    """Every "<number word> live dashboards" gets the counted number, keeping the capital letter of the sentence."""
    return _DASH.sub(lambda m: (dashboard_count.WORD.capitalize() if m.group(1)[0].isupper() else dashboard_count.WORD) + m.group(2), text)
CAL = "https://cal.com/lumic/20-minute-call"
# The footer and Organization share the same description of the offer.
TAGLINE = "AI automation and custom software, built and maintained by lumic."
# Google Fonts: loaded without blocking render (a preload that turns into the stylesheet once it arrives; noscript fallback).
# Instrument fonts are served from /fonts/ (self-hosted, hashed, a year immutable); preload the two latin files
FONTS_LINKS = '<link rel="preload" as="font" type="font/woff2" href="/fonts/instrument-sans-latin.2ee17598a9.woff2" crossorigin>\n<link rel="preload" as="font" type="font/woff2" href="/fonts/instrument-serif-italic-latin.5a51946dff.woff2" crossorigin>'

CK = ('<span class="ck" aria-hidden="true"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2.2" '
      'stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 8.5l3 3 6-7"/></svg></span>')
AR = ('<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" '
      'stroke-linejoin="round"><path d="M3 8h10M9 4l4 4-4 4"/></svg>')
ARROW = ('<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
         'stroke-linejoin="round" aria-hidden="true"><path d="M3 8h10M9 4l4 4-4 4"/></svg>')
BOOK = f'<a class="btn btn-p" href="{CAL}" target="_blank" rel="noopener">Book a free 20-minute call\n          {ARROW}</a>'
# Pricing (Christian 2026-10-12, via the Phase 5 brief): the lines are approved word for word; do not reword them.
# Free stack evaluation (Christian delta 4, 2026-12-12): the main low-friction CTA on /ai-consulting/ and
# /software-license-replacement/. Body and closing line word for word (voice-gated 0.6811 and 0.7638); the button is the
# booking link with its own label. No form, no mailto, no rates.
BOOK_EVAL = f'<a class="btn btn-p" href="{CAL}" target="_blank" rel="noopener">Book a free stack evaluation\n          {ARROW}</a>'
EVAL_BODY = ("Send lumic the software and licenses your team pays for. You get a written review back of what to keep, what to cut and "
             "what to replace, and some of it will be to keep.")
EVAL_CLOSE = "Start with the free stack evaluation. If nothing&rsquo;s worth replacing, lumic will tell you that too."


def stack_eval(sid, pre="", lead=""):
    """The free stack evaluation block (h2 + body + button); `pre` is an optional paragraph above it, `lead` an
    optional first paragraph in the right column (home: the consulting front door line, delta 5)."""
    return f"""<!-- ============ FREE STACK EVALUATION ============ -->
<section id="{sid}" aria-labelledby="{sid}-h" style="padding-top:clamp(24px,3vw,48px)">
  <div class="wrap">{pre}
    <div class="two-head rv">
      <h2 id="{sid}-h">Free stack evaluation</h2>
      <div>
        {lead}<p class="lead"{' style="margin-top:16px"' if lead else ''}>{EVAL_BODY}</p>
        <div class="cta" style="margin-top:24px">{BOOK_EVAL}</div>
      </div>
    </div>
  </div>
</section>"""


EVAL_CLOSE_BAND = f"""<!-- ============ START: the closing CTA ============ -->
<section id="start" class="band" aria-label="Start with the free stack evaluation">
  <div class="wrap">
    <div class="rv page-narrow">
      <p class="lead">{EVAL_CLOSE}</p>
      <div class="cta" style="margin-top:24px">{BOOK_EVAL}</div>
    </div>
  </div>
</section>"""
BOOK_PRICING = f'<a class="btn btn-p" href="{CAL}" target="_blank" rel="noopener">Book a call to talk real pricing\n          {ARROW}</a>'
PRICE_ONSITE = CFG["shared_copy"]["onsite"]
PRICE_AGENTS = "Managed AI from $250 to $5,000 a month, depending on scope."  # Christian 2026-11-25: one range, floor $250
PRICE_BUILD_LINE = CFG["shared_copy"]["billing"]
PRICE_BUILD = PRICE_BUILD_LINE
PRICE_FINAL = "Final pricing depends on your workflow and systems. These figures are starting points, not quotes."
# What the monthly fee covers: one list, the same on /managed-ai/ and /pricing/ ({{fee_covers}}), and one sentence for the
# Managed AI price card and llms.txt ({{fee_covers_line}}).
FEE_ROWS = [("Watching", "Every day", "watching every day"), ("Testing", "Monthly", "monthly tests"), ("Fixes", "Included", "fixes"),
            ("Upgrades as tools improve", "Included", "upgrades as tools improve"),
            ("Releases", "At night", "releases at night"),  # releases ship at night when there is a change (not "nightly")
            ("Support desk", "Included", "the support desk"), ("A monthly report on how your agent performed", "Monthly", "a report each month on how it went"),
            ("Human approval", "Built in", "human approval")]
# Written sentence, not joined from FEE_ROWS: a comma list of the rows fails the voice gate.
FEE_COVERS_LINE = ("The monthly fee covers the work after go-live, including the monthly tests. The managed part is simple. "
                   "lumic checks the agent every day and keeps the logs, then uses what it sees to improve the agent. "
                   "It fixes anything that breaks and upgrades it when better models come out. You'll get a report each month on how it went.")
FEE_COVERS_SHORT = "Watched every day, with a report each month."  # the /pricing/ card; the ledger below it is hidden on phones, so the sentence must stand alone
FEE_COVERS = ('<ul class="ledger" aria-label="Covered for each managed agent">\n'
              '        <li class="hd"><span>Each managed agent</span><span class="st">Covered</span></li>\n'
              + "\n".join(f'        <li><span>{a}</span><span class="st">{b}</span></li>' for a, b, _ in FEE_ROWS) + "\n      </ul>")
# The short pricing block on home and the Services hub (the same card and ledger as the offers above it); links /pricing/.
PRICING_BLOCK = f"""<article class="keep rv" id="pricing">
      <div>
        <h3>Free consultation.</h3>
        <p>{PRICE_ONSITE}</p>
        <p>{PRICE_BUILD}</p>
        <p>{PRICE_AGENTS}</p>
        <p>{PRICE_FINAL}</p>
        <div class="cta">
          {BOOK_PRICING}
          <a class="btn btn-g" href="/pricing/">See pricing {ARROW}</a>
        </div>
      </div>
      <ul class="ledger" aria-label="Pricing at a glance">
        <li class="hd"><span>At a glance</span></li>
        <li><span>Consultation</span><span class="st">Free</span></li>
        <li><span>On-site work</span><span class="st">$1,500/day</span></li>
        <li><span>The build</span><span class="st">Own rate, billed separately</span></li>
        <li><span>Managed AI</span><span class="st">Monthly retainer</span></li>
      </ul>
    </article>"""
# Inner-page steps. How lumic works already lists the rates at a glance.
_BUILD_TEST = "lumic builds the agent or custom tool in your own systems. You know how last week’s work turned out, so you can run it again and compare the results."
_STEP_LINK = 'style="margin-top:14px"'
FOUR_STEPS = f"""<ol class="steps s4 rv">
      <li class="track" aria-hidden="true"><i></i></li>
      <li class="step"><h3>Free consultation.</h3><p>lumic starts with a free 20&#8209;minute call about the work you want help with and the software you pay for.</p><a class="founder-link" {_STEP_LINK} href="{CAL}" target="_blank" rel="noopener">Book a call →</a></li>
      <li class="step"><h3>AI consulting by the hour.</h3><p>You can book an engineer by the hour for a video call anywhere in the United States.</p><p style="margin-top:10px"><strong>{PRICE_ONSITE}</strong></p><a class="founder-link" {_STEP_LINK} href="/ai-consulting/">AI consulting by the hour →</a></li>
      <li class="step"><h3>The build.</h3><p>{_BUILD_TEST}</p><p style="margin-top:10px"><strong>{PRICE_BUILD_LINE}</strong></p><a class="founder-link" {_STEP_LINK} href="/software-license-replacement/">Replacing software licenses →</a><a class="founder-link" style="margin-top:6px" href="/ai-implementation/">Custom builds →</a></li>
      <li class="step"><h3>Managed AI.</h3><p>lumic checks the agent daily and sends you a report each month.</p><p style="margin-top:10px"><strong>{PRICE_AGENTS}</strong></p><a class="founder-link" {_STEP_LINK} href="/managed-ai/">Managed AI →</a></li>
    </ol>"""
# The shorter home version keeps the approved day rate and managed range beside the relevant service.
HOME_LADDER = f"""<ol class="steps s4">
      <li class="step"><h3>Free 20&#8209;minute call</h3><p>Bring one job your team does by hand. Send your software list and you’ll get a written note on what to keep, cut or replace, free of charge.</p>
        <a class="more-link" href="/software-license-replacement/#audit">Free stack evaluation →</a></li>
      <li class="step"><h3>AI consultation</h3><p>{CFG["shared_copy"]["hourly"]}</p>
        <a class="more-link" href="/ai-consulting/">What an hour covers →</a></li>
      <li class="step"><h3>On-site review</h3><p>{PRICE_ONSITE}</p>
        <a class="more-link" href="/ai-consulting/">On-site consulting →</a></li>
      <li class="step"><h3>Build and support</h3><p>{PRICE_BUILD_LINE}</p><p><strong>{PRICE_AGENTS}</strong></p>
        <div class="link-row"><a class="more-link" href="/ai-implementation/">Custom builds →</a><a class="more-link" href="/managed-ai/">Managed AI →</a></div></li>
    </ol>"""
# The same four steps with their price lines taken out, for a page that shows the prices in one other place
# (/how-lumic-works/: its "lumic at a glance" block carries all four price lines). {{four_steps_plain}}
FOUR_STEPS_PLAIN = re.sub(r'<p style="margin-top:10px"><strong>.*?</strong></p>', "", FOUR_STEPS)
FOUR_STEPS_PLAIN = FOUR_STEPS_PLAIN.replace(
    _BUILD_TEST, _BUILD_TEST + " Before you agree to the build, you’ll see what it costs and how long it will take, in writing."
)
# Shared blocks a page can render; a page's date moves when one it renders changes (shared_block_date).
SHARED_BLOCKS = {**CFG["shared_copy"], "pricing_block": PRICING_BLOCK, "pricing_section": PRICING_BLOCK,
                 "system_items": system_rows(), "payroll_items": system_items(PAYROLL),
                 "four_steps": FOUR_STEPS, "four_steps_plain": FOUR_STEPS_PLAIN, "fee_covers": FEE_COVERS, "fee_covers_line": FEE_COVERS_LINE,
                 "fee_covers_short": FEE_COVERS_SHORT, "price_build": PRICE_BUILD, "price_agents": PRICE_AGENTS,
                 "price_build_line": PRICE_BUILD_LINE, "price_final": PRICE_FINAL}
assert FOUR_STEPS_PLAIN.count("$") == 0 and FOUR_STEPS_PLAIN.count('class="step"') == 4


def glance_items():
    """The "lumic at a glance" facts (pages.json "glance"): all of them open llms.txt (scripts/build_markdown.py); the ones
    marked "page" show on /how-lumic-works/ ({{at_a_glance}}) as a <dl>, two by two from 960px (site.css .glance)."""
    return "\n".join(f'      <div><dt>{esc(g["q"])}</dt><dd>{curly(g.get("html") or esc(g["a"]))}</dd></div>'
                     for g in CFG["glance"] if g.get("page"))


# The pricing block as its own section (home, and the service / industry / system pages before the checklist).
PRICING_SECTION = f"""<!-- ============ PRICING ============ -->
<section id="plans" aria-label="Pricing">
  <div class="wrap">
    {PRICING_BLOCK}
  </div>
</section>"""


def checklist(path):
    """The free-checklist form section (the same markup on home, the industry pages and month-end close)."""
    return f"""<!-- ============ CHECKLIST ============ -->
<section id="checklist" aria-labelledby="checklist-h">
  <div class="wrap">
    <div class="runs rv" data-checklist>
      <h2 id="checklist-h">Month-End Red Flags Service Firms Usually Miss</h2>
      <p class="lead">Ten month-end mistakes in AP, billing, payroll and the close, on one page. Enter an email and the checklist downloads right away.</p>
      <form class="ck-form cta" method="post" action="/api/checklist" novalidate style="margin-top:20px;flex-wrap:wrap">
        <input type="hidden" name="page" value="{path}">
        <input type="email" name="email" required autocomplete="email" inputmode="email" spellcheck="false" aria-label="Email address" aria-describedby="ck-msg" placeholder="you@company.com">
        <input type="text" name="website" tabindex="-1" autocomplete="off" aria-hidden="true" style="position:absolute;left:-9999px;width:1px;height:1px;opacity:0">
        <button class="btn btn-p" type="submit">Get the checklist</button>
      </form>
      <p class="pfilms-note" id="ck-msg" data-ck-msg role="status" aria-live="polite">One email field. No spam, no trackers.</p>
    </div>
  </div>
</section>"""


BRAND = 'lum<span class="idot">&#305;<span class="idot-dot"></span></span>c'
AREA = [{"@type": "City", "name": "St. Louis, Missouri"}] + [
    {"@type": "AdministrativeArea", "name": n} for n in (
        "St. Louis County, Missouri", "St. Charles County, Missouri", "Jefferson County, Missouri", "Franklin County, Missouri",
        "Madison County, Illinois", "St. Clair County, Illinois")]


def esc(s):
    return html.escape(s, quote=True)


def nav(current, home=False):
    items = []
    for n in CFG["nav"]:
        cls = ' class="nav-opt"' if n.get("opt") else ""
        cur = ' aria-current="page"' if n["href"] == current else ""
        items.append(f'        <li{cls}><a href="{n["href"]}"{cur}>{esc(n["label"])}</a></li>')
    return (f'<header class="nav">\n  <div class="wrap nav-in">\n'
            f'    <a class="brand" href="{"#top" if home else "/"}" aria-label="lumic home">{BRAND}</a>\n'
            f'    <nav aria-label="Primary">\n      <ul>\n' + "\n".join(items) + '\n      </ul>\n    </nav>\n'
            f'    <a class="btn btn-p" href="{CAL}" target="_blank" rel="noopener">Book a free 20-minute call {ARROW}</a>\n  </div>\n</header>')


def footer(home=False):
    groups = {"Services": [], "Workflows": [], "Company": [], "Locations": []}
    for n in CFG["footer"]:
        path = n["href"]
        if n.get("group") == "Locations" or path.startswith("/st-louis/"):
            group = "Locations"
        elif path.startswith(("/services/", "/systems/", "/industries/")) and path != "/services/":
            group = "Workflows"
        elif path in {"/services/", "/ai-consulting/", "/ai-agent-skills/", "/managed-ai/", "/ai-implementation/",
                      "/software-license-replacement/", "/pricing/", "/remote-ai-automation/"}:
            group = "Services"
        else:
            group = "Company"
        ext = ' target="_blank" rel="noopener"' if n["href"].startswith("http") else ""
        groups[group].append(f'<li><a href="{path}"{ext}>{esc(n["label"])}</a></li>')
    columns = "\n".join(f'        <div><p>{name}</p><ul>{"".join(links)}</ul></div>' for name, links in groups.items())
    return (f'<footer>\n  <div class="wrap">\n    <div class="f-top">\n      <div>\n'
            f'        <a class="brand" href="{"#top" if home else "/"}" aria-label="lumic home">{BRAND}</a>\n'
            f'        <p>{TAGLINE}</p>\n        <p><a href="tel:+16189796837">(618) 979-6837</a></p>\n      </div>\n'
            f'      <nav aria-label="Footer" class="f-links">\n{columns}\n      </nav>\n    </div>\n'
            f'    <p class="f-bot"><span>© 2026 lumic</span><a href="/st-louis/">Serving Greater St. Louis, Missouri and Illinois</a><a href="/privacy/">Privacy</a></p>\n'
            f'  </div>\n</footer>')


# Shared closing invitation on the inner pages.
CONTACT = f"""<!-- ============ CONTACT ============ -->
<section class="contact" id="contact" aria-labelledby="contact-h" style="padding-top:clamp(40px,5vw,64px);padding-bottom:clamp(56px,6vw,88px)">
  <div class="wrap">
    <div class="cc rv">
      <div class="cc-l">
        <h2 id="contact-h">Where does your team <em class="s">lose time?</em></h2>
        <div class="cc-act">
          <a class="btn btn-p" href="{CAL}" target="_blank" rel="noopener">Book a free 20-minute call {ARROW}</a>
          <span class="or">or write to lumic</span>
          <a class="ce-mail" href="mailto:hello@get-lumic.com?subject=lumic%20intro%20call">hello@get-lumic.com {ARROW}</a>
        </div>
      </div>
      <div class="cc-r">
        <div class="who">
          <div class="faces"><img src="/img/founders/christian.jpg" alt="Christian Gonzenbach" width="56" height="56" loading="lazy" decoding="async"><img src="/img/founders/josh.jpg" alt="Joshua Wittenauer" width="56" height="56" loading="lazy" decoding="async"></div>
          <p>A <b>senior engineer</b> leads each engagement.</p>
        </div>
        <div>
          <p class="cc-k">How do you get started?</p>
          <ol class="nx">
            <li><span class="n">1</span><div><b>What do you still do by hand?</b>
              <span>Tell an engineer about it on a free 20-minute call.</span></div></li>
            <li><span class="n">2</span><div><b>What part of the job is worth automating?</b>
              <span>Work it through with an engineer on a video call. You pay by the hour and can stop there.</span></div></li>
            <li><span class="n">3</span><div><b>What would you get for your money?</b>
              <span>The written proposal spells out the work, the cost and the schedule.</span></div></li>
          </ol>
        </div>
      </div>
    </div>
  </div>
</section>"""


def curly(s):
    """Straight apostrophes in FAQ copy become typographic ones (attribute quotes are double quotes, so untouched)."""
    return s.replace("&#x27;", "\u2019").replace("'", "\u2019")


def faq_items(items, indent="            "):
    # Questions carry no tick icon (a tick reads as "done"); li.q drops the icon column
    out = []
    for f in items:
        a = curly(f.get("html") or esc(f["a"]))
        out.append(f'{indent}<li class="q"><div><h3>{esc(curly(f["q"]))}</h3><p>{a}</p></div></li>')
    return "\n".join(out)


def faq_ld(items, at):
    return {"@type": "FAQPage", "@id": at, "mainEntity": [
        {"@type": "Question", "name": curly(f["q"]), "acceptedAnswer": {"@type": "Answer", "text": curly(ld_text(f))}} for f in items]}


def ld_text(f):
    """The answer as the page shows it: the html variant (with its "Details: ..." link sentence) as plain text."""
    if not f.get("html"):
        return f["a"]
    return html.unescape(re.sub(r"<[^>]+>", "", f["html"])).replace("\u2011", "-")


# One "Related" list per page (at most 4 links, placed last, before the contact block): {{related /a/ /b/ ...}}
LABELS = {"/software-license-replacement/": "Software license replacement", "/services/": "Services", "/ai-implementation/": "AI implementation", "/managed-ai/": "Managed AI",
          "/ai-consulting/": "AI consulting", "/ai-agent-skills/": "AI agent skills", "/pricing/": "Pricing",
          "/how-lumic-works/": "How lumic works", "/guardrails/": "Guardrails", "/portfolio/": "Portfolio",
          "/systems/": "AI for ERP: systems lumic works with", "/faq/": "Common questions", "/st-louis/": "St.\u00a0Louis",
          "/st-louis/ai-consulting/": "AI consulting in St.\u00a0Louis", "/st-louis/metro-east/": "Metro East",
          "/forward-deployed-engineers/": "Forward Deployed Engineers",
          "/forward-deployed-engineers/small-business/": "FDEs for small and mid-size businesses",
          "/services/ap-automation/": "AP automation", "/services/cash-receipts-and-collections/": "Cash receipts and collections",
          "/services/payroll/": "Payroll", "/services/month-end-close/": "Month-end close",
          "/services/dashboards-and-reporting/": "Dashboards and reporting",
          "/services/order-desk-and-customer-service/": "Order desk and customer service",
          "/industries/manufacturing/": "Manufacturing", "/industries/distribution/": "Distribution",
          "/industries/service-firms/": "Service firms",
          "/resources/how-to-implement-ai-in-a-small-business/": "How to implement AI in a small business",
          "/resources/ai-agent-for-accounting/": "AI agents for accounting",
          "/resources/how-to-choose-an-ai-implementation-partner/": "How to choose an AI implementation partner",
          "/systems/sage-100/": "Sage 100", "/systems/sage-100/ap-automation/": "Sage 100 AP automation",
          "/systems/sage-100/ar-automation/": "Sage 100 AR automation",
          "/services/ap-automation/po-matching/": "Invoice-to-PO matching",
          "/remote-ai-automation/": "Remote AI automation", "/systems/no-api/": "ERP with no API",
          "/systems/quickbooks/": "QuickBooks", "/systems/netsuite/": "NetSuite", "/systems/sage-intacct/": "Sage Intacct",
          "/st-louis/ai-automation/": "AI automation in St.\u00a0Louis",
          "/resources/what-to-automate-first-in-a-st-louis-business/": "What to automate first",
          "/resources/how-to-choose-an-ai-consultant-in-st-louis/": "How to choose an AI consultant in St.\u00a0Louis",
          "/resources/how-much-does-ai-consulting-cost-in-st-louis/": "What AI consulting costs in St.\u00a0Louis",
          "/systems/business-central/": "Business Central", "/systems/acumatica/": "Acumatica", "/systems/xero/": "Xero"}


def related(hrefs):
    assert 1 <= len(hrefs) <= 4, f"related: {len(hrefs)} links (at most 4)"
    items = "".join(f'<li><a class="more-link" href="{h}">{esc(LABELS[h])} {ARROW}</a></li>' for h in hrefs)
    return (f'<!-- ============ RELATED ============ -->\n<section class="related-s" aria-labelledby="related-h">\n  <div class="wrap">\n'
            f'    <h2 class="related-h" id="related-h">Related</h2>\n    <ul class="links">{items}</ul>\n  </div>\n</section>')


def trail(p):
    """The levels between Home and the page: optional "ancestors" (a list, from the top level down), then the optional "parent"."""
    return list(p.get("ancestors", [])) + ([p["parent"]] if p.get("parent") else [])


def crumbs(p):
    # middle levels, e.g. "parent": {"label": "Services", "href": "/services/"}; "ancestors" adds levels above the parent
    mid = "".join(f'<li><a href="{x["href"]}">{esc(x["label"])}</a></li>' for x in trail(p))
    return (f'<nav class="crumbs" aria-label="Breadcrumb"><ol><li><a href="/">Home</a></li>{mid}'
            f'<li aria-current="page">{esc(p["crumb"])}</li></ol></nav>')


def page_lastmod(p):
    """The date a page last changed: the sitemap's lastmod and the JSON-LD dateModified, from the same git dates. A page's date
    moves with its own src files and its own pages.json entry only (SEO Scout 2026-12-01: real per-page dates, not one build date)."""
    files = [SRC / f'{p["id"]}.html'] + ([SRC / f'{p["id"]}.jsonld'] if (SRC / f'{p["id"]}.jsonld').exists() else [])
    dates = [lastmod(*files), entry_lastmod(p["id"])]
    # Shared pages.json lists a page renders (SEO & AEO 2026-12-06: /faq/ kept its old date after its FAQ changed)
    if p["id"] == "faq":
        dates.append(section_lastmod("faq", lambda items: items))
    if p["id"] == "how-lumic-works":
        dates.append(section_lastmod("glance", lambda items: [g for g in items if g.get("page")]))
    # Shared blocks set in this script (SEO & AEO 2026-12-06: /pricing/ and /ai-implementation/ kept old dates after the
    # Managed AI step and fee lines changed). A page that renders a block takes the date that block's text last changed.
    src = files[0].read_text(encoding="utf-8")
    dates += [shared_block_date(k) for k in SHARED_BLOCKS if "{{" + k + "}}" in src]
    return max(dates)


SHARED_BLOCKS_FILE = ROOT / "scripts" / "shared-blocks.json"
_SB = {}


def shared_block_date(key):
    """The date a shared block's text last changed, kept in scripts/shared-blocks.json by its sha256. A changed block gets
    today's date and the file is rewritten; commit it with the build so the next build keeps the date."""
    if not _SB:
        _SB.update(json.loads(SHARED_BLOCKS_FILE.read_text(encoding="utf-8")) if SHARED_BLOCKS_FILE.exists() else {"_": {}})
    sha = hashlib.sha256(SHARED_BLOCKS[key].encode("utf-8")).hexdigest()[:16]
    rec = _SB.get(key)
    if not rec or rec["sha"] != sha:
        _SB[key] = rec = {"sha": sha, "date": datetime.date.today().isoformat()}
        SHARED_BLOCKS_FILE.write_text(json.dumps({k: v for k, v in sorted(_SB.items()) if k != "_"}, indent=2) + "\n", encoding="utf-8", newline="\n")
    return rec["date"]


_PJ_AT = {}
_PJ_LOG = []


def _pages_at(sha):
    """pages.json's page entries at one commit, by id (cached)."""
    if sha not in _PJ_AT:
        out = subprocess.run(["git", "-C", str(ROOT), "show", f"{sha}:scripts/pages.json"], capture_output=True).stdout.decode("utf-8")
        try:
            _PJ_AT[sha] = {x["id"]: x for x in json.loads(out)["pages"]}
        except ValueError:
            _PJ_AT[sha] = {}
    return _PJ_AT[sha]


_SEC_AT = {}


def section_lastmod(key, pick):
    """The date of the last commit that changed pick(pages.json[key]), a shared list a page renders (today when the working copy differs)."""
    def at(sha):
        if (sha, key) not in _SEC_AT:
            out = subprocess.run(["git", "-C", str(ROOT), "show", f"{sha}:scripts/pages.json"], capture_output=True).stdout.decode("utf-8")
            try:
                _SEC_AT[(sha, key)] = json.loads(out).get(key, [])
            except ValueError:
                _SEC_AT[(sha, key)] = []
        return pick(_SEC_AT[(sha, key)])
    entry_lastmod("")  # fills _PJ_LOG
    today = datetime.date.today().isoformat()
    cur = pick(json.loads(io.open(ROOT / "scripts" / "pages.json", encoding="utf-8").read()).get(key, []))
    if not _PJ_LOG or at(_PJ_LOG[0][0]) != cur:
        return today
    for i, (sha, day) in enumerate(_PJ_LOG):
        before = at(_PJ_LOG[i + 1][0]) if i + 1 < len(_PJ_LOG) else None
        if at(sha) != before:
            return day
    return today


def entry_lastmod(pid):
    """The date of the last commit that changed this page's own pages.json entry (today when the working copy differs)."""
    if not _PJ_LOG:
        log = subprocess.run(["git", "-C", str(ROOT), "log", "--format=%H %cs", "--", "scripts/pages.json"], capture_output=True, text=True).stdout
        _PJ_LOG.extend(tuple(l.split()) for l in log.splitlines() if l.strip())
    today = datetime.date.today().isoformat()
    cur = {x["id"]: x for x in json.loads(io.open(ROOT / "scripts" / "pages.json", encoding="utf-8").read())["pages"]}.get(pid)
    if not _PJ_LOG or _pages_at(_PJ_LOG[0][0]).get(pid) != cur:
        return today
    for i, (sha, day) in enumerate(_PJ_LOG):
        before = _pages_at(_PJ_LOG[i + 1][0]).get(pid) if i + 1 < len(_PJ_LOG) else None
        if _pages_at(sha).get(pid) != before:
            return day
    return today


# lumic is based in St. Louis and can work with businesses anywhere in the United States (the owner, 2026-11-25): a Service
# node's "@AREA" is the country first, then the local areas; the local pages (/st-louis/...) keep the local list only.
AREA_US = [{"@type": "Country", "name": "United States"}] + AREA


def page_ld(p):
    url = SITE + p["path"]
    modified = page_lastmod(p)
    graph = [
        {"@type": p["type"], "@id": url + "#webpage", "url": url, "name": p["title"], "description": p["description"],
         "inLanguage": "en", "about": {"@id": SITE + "/#org"}, "publisher": {"@id": SITE + "/#org"},
         "isPartOf": {"@id": SITE + "/#website"}, "breadcrumb": {"@id": url + "#breadcrumb"}, "dateModified": modified},
        {"@type": "BreadcrumbList", "@id": url + "#breadcrumb", "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(
                [("Home", SITE + "/")] + [(x["label"], SITE + x["href"]) for x in trail(p)]
                + [(p["crumb"], url)])]},
    ]
    extra = SRC / f'{p["id"]}.jsonld'
    if extra.exists():
        graph += expand_copy(json.loads(io.open(extra, encoding="utf-8").read()))
        for g in graph:  # an Article carries the same build-stamped date as its page (never hand-typed)
            if isinstance(g, dict) and g.get("@type") == "Article":
                g["dateModified"] = modified
    if p.get("about_software"):  # a systems page is also about the software it works with
        graph[0]["about"] = [{"@id": SITE + "/#org"}, {"@type": "SoftwareApplication", "name": p["about_software"],
                                                       "applicationCategory": "BusinessApplication"}]
    if p.get("systems_hub"):  # the hub lists its system pages
        kids = [x for x in CFG["pages"] if x.get("parent", {}).get("href") == "/systems/"]
        graph.append({"@type": "ItemList", "@id": url + "#systems", "name": "Systems pages", "numberOfItems": len(kids),
                      "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": x["crumb"], "url": SITE + x["path"]}
                                          for i, x in enumerate(kids)]})
    if p.get("main_service"):  # pages.json "main_service": the page's own Service node (its .jsonld) is the WebPage's mainEntity
        graph[0]["mainEntity"] = {"@id": url + "#service"}
    if p["id"] == "faq":
        graph.append(faq_ld(CFG["faq"], url + "#faq"))
    if p.get("faq"):  # a page's own questions (pages.json "faq"), shown by {{page_faq}} and marked up from the same list
        graph.append(faq_ld(p["faq"], url + "#faq"))
    if p["id"] == "portfolio":  # one Service per card, read from the cards themselves (no Review or rating markup)
        src = io.open(SRC / "portfolio.html", encoding="utf-8").read()
        cards = re.findall(r'<article class="pf"[^>]*>.*?<h3>(.*?)</h3>\s*<p>(.*?)</p>', src, re.S)
        plain = lambda s: html.unescape(re.sub(r"<[^>]+>", "", s)).strip()
        graph[0]["mainEntity"] = {"@id": url + "#items"}
        graph.append({"@type": "ItemList", "@id": url + "#items", "numberOfItems": len(cards), "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "item": {"@type": "Service", "name": plain(n), "description": plain(d),
                                                             "provider": {"@id": SITE + "/#org"}}}
            for i, (n, d) in enumerate(cards)]})

    def fill(x):
        if x == "@AREA":
            return AREA if p["path"].startswith("/st-louis/") else AREA_US
        if isinstance(x, dict):
            if x.get("@type") == "Offer" and x.get("name") in ("On-site work", "On-site day"):
                x = {**x, "eligibleRegion": {"@type": "Place", "name": "Greater St. Louis"}}
            return {k: fill(v) for k, v in x.items()}
        if isinstance(x, list):
            return [fill(v) for v in x]
        return x
    return {"@context": "https://schema.org", "@graph": fill(graph)}


def arrows(text):
    """One arrow on every link (audit P3-3): a text arrow at the end of a link becomes the SVG arrow."""
    return text.replace('<span aria-hidden="true">→</span>', ARROW).replace(' →</a>', f' {ARROW}</a>')


def polish_tables(body):
    """Each .dt table: every td gets data-label from its column header (phones show it above the cell), and its
    .dt-wrap becomes a named, focusable region (it scrolls on narrow screens), named by the section heading above it."""
    def one_table(m):
        t = m.group(0)
        head = re.search(r"<thead>(.*?)</thead>", t, re.S)
        if not head:
            return t
        labels = [html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<th[^>]*>(.*?)</th>", head.group(1), re.S)]
        def row(r):
            cells = list(re.finditer(r"<(td|th)(\b[^>]*)>", r.group(0)))
            out, last = [], 0
            for i, c in enumerate(cells):
                out.append(r.group(0)[last:c.start()])
                tag, attrs = c.group(1), c.group(2)
                if tag == "td" and i < len(labels) and labels[i] and "data-label" not in attrs:
                    attrs += f' data-label="{esc(labels[i])}"'
                out.append(f"<{tag}{attrs}>")
                last = c.end()
            return "".join(out) + r.group(0)[last:]
        tb = re.search(r"<tbody>.*?</tbody>", t, re.S)
        return t[:tb.start()] + re.sub(r"<tr\b.*?</tr>", row, tb.group(0), flags=re.S) + t[tb.end():] if tb else t
    body = re.sub(r'<table class="dt".*?</table>', one_table, body, flags=re.S)
    def wrap(m):
        ids = re.findall(r'<h2 id="([^"]+)"', body[:m.start()])
        name = f' aria-labelledby="{ids[-1]}"' if ids else ""
        return f'<div class="dt-wrap{m.group(1)}" role="region" tabindex="0"{name}>'
    return re.sub(r'<div class="dt-wrap([^"]*)">', wrap, body)


# Pages checked by the 2026-12-02 UI review with top-aligned long split rows; the rest of the site keeps its layout
# until the design-system makeover reviews it.
TOP_ALIGN_PAGES = {"remote-ai-automation", "systems-no-api", "systems", "sage-100", "netsuite", "ai-consulting",
                   "ap-automation", "how-lumic-works"}


def top_align(body):
    """A split row (.two-head) whose lead runs long (over about 4 lines) aligns to the top, so its heading does not sink."""
    def one(m):
        text = re.sub(r"<[^>]+>", "", m.group(0))
        return m.group(0).replace('<div class="two-head rv">', '<div class="two-head top rv">', 1) if len(text) > 380 else m.group(0)
    return re.sub(r'<div class="two-head rv">.*?</p>\s*</div>', one, body, flags=re.S)


# One family of riverfront prints. The Arch is reserved for the city and home.
def hero_print(page):
    if page["id"] == "st-louis":
        return "arch"
    if page["id"] == "st-louis-ai-consulting":
        return "busch"
    if page["path"].startswith(("/resources/", "/st-louis/", "/systems/")) or page["id"] in {
        "pricing", "managed-ai", "remote-ai-automation", "how-lumic-works", "forward-deployed-engineers",
        "service-firms", "faq", "guardrails", "ai-consulting",
    }:
        return "map"
    return "bridge"


def build_page(p):
    url = SITE + p["path"]
    body = io.open(SRC / f'{p["id"]}.html', encoding="utf-8").read().rstrip()
    for k, v in {"{{system_items}}": system_rows(), "{{payroll_items}}": system_items(PAYROLL),
                 "{{crumbs}}": crumbs(p), "{{ck}}": CK, "{{lck}}": CK, "{{ar}}": AR, "{{book}}": BOOK, "{{book_eval}}": BOOK_EVAL, "{{stack_eval_audit}}": stack_eval("audit"), "{{stack_eval_hub}}": stack_eval("evaluation"), "{{eval_close}}": EVAL_CLOSE_BAND,
                 "{{book_pricing}}": BOOK_PRICING, "{{pricing_block}}": PRICING_BLOCK, "{{pricing_section}}": PRICING_SECTION, "{{checklist}}": checklist(p["path"]), "{{price_onsite}}": PRICE_ONSITE,
                 "{{price_build}}": PRICE_BUILD, "{{price_agents}}": PRICE_AGENTS, "{{four_steps}}": FOUR_STEPS, "{{four_steps_plain}}": FOUR_STEPS_PLAIN, "{{at_a_glance}}": glance_items(), "{{price_build_line}}": PRICE_BUILD_LINE, "{{fee_covers}}": FEE_COVERS, "{{fee_covers_line}}": FEE_COVERS_LINE, "{{fee_covers_short}}": FEE_COVERS_SHORT, "{{price_final}}": PRICE_FINAL, "{{arrow}}": ARROW,
                 "{{faq_items}}": faq_items(CFG["faq"], "        "),
                 "{{page_faq}}": faq_items(p.get("faq", []), "        "),
                 "{{updated}}": '<p class="pf-meta">Updated ' + datetime.date.fromisoformat(page_lastmod(p)).strftime("%B %Y") + "</p>",
                 "{{reviewed}}": '<p class="pf-meta">Last reviewed: ' + datetime.date.fromisoformat(page_lastmod(p)).strftime("%B %Y") + "</p>"}.items():
        body = body.replace(k, v)
    body = shared_copy(body)
    # Link short answers to the single full review policy on this page.
    if body.count(PRICE_ONSITE) > 1:
        raise ValueError(f"{p['path']}: duplicate on-site terms")
    if 'href="#on-site-review"' in body:
        if PRICE_ONSITE not in body:
            raise ValueError(f"{p['path']}: missing on-site terms")
        body = body.replace(PRICE_ONSITE, f'<span id="on-site-review">{PRICE_ONSITE}</span>')
    body = re.sub(r"\{\{related ([^}]+)\}\}", lambda m: related(m.group(1).split()), body)
    assert "{{" not in body, f'{p["id"]}: unfilled token {re.search(r"{{.*?}}", body).group(0)}'
    body = body.replace('class="wrap hero-grid solo"', f'class="wrap hero-grid" data-print="{hero_print(p)}"', 1)
    body = arrows(dashboards(body))
    body = polish_tables(body)
    if p["id"] in TOP_ALIGN_PAGES:
        body = top_align(body)
    t, d = esc(p["title"]), esc(p["description"])
    ld = json.dumps(page_ld(p), ensure_ascii=False, separators=(",", ":"))
    doc = f"""<!DOCTYPE html>
<!-- get-lumic.com: written by scripts/build_pages.py from src/pages/{p["id"]}.html and scripts/pages.json. Edit those, not this file. -->
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{t}</title>
<meta name="description" content="{d}">
<link rel="canonical" href="{url}">
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="icon" type="image/svg+xml" href="/favicon.svg">
<link rel="alternate" type="text/markdown" href="{p["path"]}index.md" title="{esc(p["crumb"])}, as markdown">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta name="theme-color" content="#ffffff">

<meta property="og:type" content="website">
<meta property="og:site_name" content="lumic">
<meta property="og:url" content="{url}">
<meta property="og:title" content="{t}">
<meta property="og:description" content="{d}">
<meta property="og:image" content="{SITE}/og-image.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">

<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{t}">
<meta name="twitter:description" content="{d}">
<meta name="twitter:image" content="{SITE}/og-image.png">
<script type="application/ld+json">{ld}</script>
{FONTS_LINKS}
<link rel="stylesheet" href="{versioned("/site.css")}">
</head>
<body>
<a class="skip" href="#main">Skip to content</a>

{nav(p["path"])}

<main id="main">
{body}

{CONTACT}
</main>

{footer()}

<script src="{versioned("/site.js")}"></script>
</body>
</html>
"""
    out = PUB / p["path"].strip("/") / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    io.open(out, "w", encoding="utf-8", newline="\n").write(doc)
    return out


def stamp(text, name, new, comment=("<!-- ", " -->")):
    a, b = f"{comment[0]}{name}:start{comment[1]}", f"{comment[0]}{name}:end{comment[1]}"
    pat = re.compile(re.escape(a) + r".*?" + re.escape(b), re.S)
    assert len(pat.findall(text)) == 1, f"marker {name} not found exactly once"
    return pat.sub(lambda m: f"{a}\n{new}\n{b}", text)


def build_home():
    f = PUB / "index.html"
    modified = lastmod(f)  # before the write below, so a rebuild with no change keeps the committed date
    h = io.open(f, encoding="utf-8").read()
    h = stamp(h, "nav", nav("/", home=True))
    h = stamp(h, "footer", footer(home=True))
    h = stamp(h, "steps", "    " + HOME_LADDER)
    h = stamp(h, "systems", system_rows())
    questions = CFG["home_faq"]
    h = stamp(h, "questions", "\n".join(
        f'      <details><summary>{esc(curly(item["q"]))}</summary><p>{esc(curly(item["a"]))}</p></details>'
        for item in questions))
    m = re.search(r'(<script type="application/ld\+json">)(.*?)(</script>)', h, re.S)
    ld = json.loads(m.group(2))
    ld["@graph"] = [g for g in ld["@graph"] if g.get("@type") != "FAQPage"]
    # Reuse the leadership page’s canonical Person IDs, photos and profiles on home.
    people = json.loads((SRC / "how-lumic-works.jsonld").read_text(encoding="utf-8"))
    org = next(g for g in ld["@graph"] if g.get("@id") == SITE + "/#org")
    org["slogan"] = TAGLINE
    org["description"] = CFG["summary"] + " " + PRICE_ONSITE + " " + PRICE_BUILD_LINE
    # Preserve the existing sameAs references while ordering the named systems from the catalog.
    topics = org["knowsAbout"]
    named = {t["name"] if isinstance(t, dict) else t: t for t in topics}
    other = [t for name, t in named.items() if name not in SYSTEMS]
    org["knowsAbout"] = [named.get(name, name) for name in SYSTEMS] + other

    # The hourly call and the on-site day are distinct offers. Never attach the
    # monthly support price to the implementation service itself.
    offers = org["hasOfferCatalog"]["itemListElement"]
    for offer in offers:
        if offer["name"] == "AI consulting":
            offer["description"] = CFG["shared_copy"]["hourly"]
        elif offer["name"] == "AI workflow automation":
            offer["description"] = CFG["summary"]
        elif offer["name"] == "Managed AI":
            offer["description"] = PRICE_BUILD_LINE + " " + PRICE_AGENTS
    service = next(g for g in ld["@graph"] if g.get("@id") == SITE + "/#service")
    service["description"] = CFG["summary"] + " " + PRICE_BUILD_LINE
    service["isRelatedTo"] = {"@id": SITE + "/managed-ai/#service"}
    org["founder"] = [person for person in people if person["@type"] == "Person"]
    title = html.unescape(re.search(r"<title>(.*?)</title>", h).group(1))
    desc = html.unescape(re.search(r'<meta name="description" content="(.*?)">', h).group(1))
    webpage = {"@type": "WebPage", "@id": SITE + "/#webpage", "url": SITE + "/", "name": title, "description": desc, "inLanguage": "en",
               "about": {"@id": SITE + "/#org"}, "publisher": {"@id": SITE + "/#org"}, "isPartOf": {"@id": SITE + "/#website"},
               "dateModified": modified}
    website = {"@type": "WebSite", "@id": SITE + "/#website", "url": SITE + "/", "name": "lumic", "inLanguage": "en",
               "publisher": {"@id": SITE + "/#org"}}
    ld["@graph"] = [g for g in ld["@graph"] if g.get("@id") not in (webpage["@id"], website["@id"])] + [website, webpage, faq_ld(questions, SITE + "/#faq")]
    h = h[:m.start(2)] + json.dumps(ld, ensure_ascii=False, separators=(",", ":")) + h[m.end(2):]
    h = arrows(dashboards(h))
    io.open(f, "w", encoding="utf-8", newline="\n").write(h)
    llms = PUB / "llms.txt"
    text = dashboards(io.open(llms, encoding="utf-8").read())  # read it before the write opens (and empties) the file
    io.open(llms, "w", encoding="utf-8", newline="\n").write(text)


def lastmod(*files):
    dates = []
    for f in files:
        rel = str(Path(f).relative_to(ROOT)).replace("\\", "/")
        dirty = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--", rel], capture_output=True, text=True).stdout.strip()
        d = subprocess.run(["git", "-C", str(ROOT), "log", "-1", "--format=%cs", "--", rel], capture_output=True, text=True).stdout.strip()
        dates.append(datetime.date.today().isoformat() if dirty or not d else d)
    return max(dates)


def build_static_chrome():
    # Same accessible navigation as the rest of the site, without rewriting legal copy.
    for path in ("privacy/index.html", "404.html"):
        f = PUB / path
        page = stamp(f.read_text(encoding="utf-8"), "nav", nav("/" + path))
        f.write_text(stamp(page, "footer", footer()), encoding="utf-8", newline="\n")


def build_sitemap():
    urls = [("/", lastmod(PUB / "index.html"))]
    urls += [(p["path"], page_lastmod(p)) for p in CFG["pages"]]
    urls += [("/privacy/", lastmod(PUB / "privacy" / "index.html"))]
    body = "".join(f"  <url>\n    <loc>{SITE}{u}</loc>\n    <lastmod>{d}</lastmod>\n  </url>\n" for u, d in urls)
    io.open(PUB / "sitemap.xml", "w", encoding="utf-8", newline="\n").write(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{body}</urlset>\n')


VERSIONED = ("/site.css", "/home.css", "/site.js")  # a year of cache, by exact hash (src/worker.js ASSET_V)


def build_worker():
    f = ROOT / "src" / "worker.js"
    w = io.open(f, encoding="utf-8").read()
    paths = ["/"] + [p["path"] for p in CFG["pages"]]
    w = stamp(w, "md-pages", "const MD_PAGES = new Set(" + json.dumps(paths) + ");", ("// ", ""))
    w = stamp(w, "asset-v", "const ASSET_V = " + json.dumps(dict(versioned(u).split("?v=") for u in VERSIONED)) + ";", ("// ", ""))
    io.open(f, "w", encoding="utf-8", newline="\n").write(w)


def versioned(url):
    """/site.css -> /site.css?v=<hash>. Line endings are normalised so every machine gets the same hash."""
    data = (PUB / url.lstrip("/")).read_bytes().replace(b"\r\n", b"\n")
    return f"{url}?v={hashlib.sha256(data).hexdigest()[:8]}"


def version_home_css():
    """Stamp the home page's own stylesheet links. Runs before build_home() reads the page's date."""
    f = PUB / "index.html"
    original = updated = f.read_text(encoding="utf-8")
    for url in ("/site.css", "/home.css"):
        updated, n = re.subn(r'href="' + re.escape(url) + r'(?:\?v=[0-9a-f]+)?"', f'href="{versioned(url)}"', updated)
        assert n == 1, f"home: {url} linked {n} times"
    if updated != original:
        f.write_text(updated, encoding="utf-8", newline="\n")


def version_prints():
    """Refresh immutable print URLs whenever the WebP bytes change."""
    versions = {f"/img/{p.name}": hashlib.sha256(p.read_bytes()).hexdigest()[:8]
                for p in (PUB / "img").glob("*.webp")}
    for path in (PUB / "index.html", PUB / "site.css", ROOT / "docs/homepage-mockups/index.html"):
        original = path.read_text(encoding="utf-8")
        updated = original
        for url, digest in versions.items():
            updated = re.sub(re.escape(url) + r"(?:\?v=[0-9a-f]+)?", f"{url}?v={digest}", updated)
        if updated != original:
            path.write_text(updated, encoding="utf-8", newline="\n")


def main():
    version_prints()
    version_home_css()  # after version_prints(), which can change site.css
    for p in CFG["pages"]:
        print("wrote", build_page(p).relative_to(ROOT))
    build_home()
    build_static_chrome()
    build_sitemap()
    build_worker()
    print("home nav/footer/steps, sitemap.xml, worker md-pages stamped")


if __name__ == "__main__":
    main()
