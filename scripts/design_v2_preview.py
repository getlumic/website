"""Build the noindex design-system-v2 preview under public/design-v2/ (preview only, never promoted).

usage: py -3.11 scripts/design_v2_preview.py <path to playbook ui/v2> <path to playbook ui/canonical>

Writes:
  public/design-v2/tokens.css, components.css      copied from the playbook PR (ui/v2/)
  public/design-v2/site-v2.css                     site.css with v2 values: one radius scale, one shadow, the type scale
  public/design-v2/home/index.html                 today's homepage markup on site-v2.css (no JSON-LD, noindex)
  public/design-v2/dashboard/index.html            the v2 sample dashboard (example data)
  public/design-v2/dashboard-current/index.html    today's canonical dashboard look with the same example data
  public/design-v2/components/index.html           the v2 component sheet
The comparison page public/design-v2/index.html is hand-written and not touched here.
Nothing here is in pages.json, so it stays out of the sitemap, llms.txt, schema and the md twins.
"""
import pathlib, re, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PUB = ROOT / "public"
OUT = PUB / "design-v2"
V2 = pathlib.Path(sys.argv[1])
CANON = pathlib.Path(sys.argv[2])
NOINDEX = '<meta name="robots" content="noindex, nofollow">'


def write(rel, text):
    p = OUT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8", newline="\n")


def swap(text, old, new, count=1):
    n = text.count(old)
    assert n == count, f"expected {count} of {old[:60]!r}, found {n}"
    return text.replace(old, new)


OUT.mkdir(exist_ok=True)
for f in ("tokens.css", "components.css"):
    shutil.copyfile(V2 / f, OUT / f)

# ---- site-v2.css: today's site.css with v2 values ----
css = (PUB / "site.css").read_text(encoding="utf-8")
css = swap(css, "--r:18px;", "--r:14px;")
css = swap(css, "--sh:0 1px 2px rgba(15,23,42,.04),0 10px 30px -18px rgba(15,23,42,.14);",
           "--sh:0 1px 2px rgba(15,23,42,.04),0 8px 24px -16px rgba(15,23,42,.18);")
css = swap(css, "--sh-lg:0 1px 2px rgba(15,23,42,.04),0 2px 6px rgba(15,23,42,.03),0 36px 70px -34px rgba(15,23,42,.28);",
           "--sh-lg:var(--sh);")
RADIUS = {"8px": "10px", "12px": "10px", "16px": "14px", "18px": "14px", "24px": "20px", "26px": "20px"}
css = re.sub(r"border-radius:(\d+px)", lambda m: "border-radius:" + RADIUS.get(m.group(1), m.group(1)), css)
SIZES = {"11px": "12px", "12.5px": "13px", "13.5px": "14px", "14.5px": "15px", "15.5px": "15px", "17px": "16px"}
css = re.sub(r"font-size:(\d+(?:\.\d+)?px)(?=[;}])", lambda m: "font-size:" + SIZES.get(m.group(1), m.group(1)), css)
# one shadow: indigo glows and the extra lifts become the single v2 shadow; focus rings stay
for glow in ("0 1px 0 rgba(255,255,255,.25) inset,0 12px 28px -14px rgba(94,92,230,.75)",
             "0 0 0 10px rgba(94,92,230,.14),0 16px 34px -14px rgba(94,92,230,.75)",
             "0 1px 2px rgba(15,23,42,.06),0 10px 24px -12px rgba(15,23,42,.35)"):
    css = swap(css, "box-shadow:" + glow, "box-shadow:var(--sh)")
# one button height: 44px targets, same padding
css = swap(css, "padding:13px 22px;border-radius:999px;", "min-height:44px;padding:0 22px;border-radius:999px;")
css = "/* design-system-v2 preview: site.css with v2 values (scripts/design_v2_preview.py). Not live. */\n" + css
write("site-v2.css", css)

# ---- v2 homepage: today's markup, v2 stylesheet ----
home = (PUB / "index.html").read_text(encoding="utf-8")
home = swap(home, '<link rel="stylesheet" href="/site.css">', '<link rel="stylesheet" href="/design-v2/site-v2.css">')
home = re.sub(r'<script type="application/ld\+json">.*?</script>\s*', "", home, flags=re.S)
home = re.sub(r'<link rel="canonical"[^>]*>\s*', "", home)
home = re.sub(r'<meta name="robots"[^>]*>\s*', "", home)
home = swap(home, '<meta charset="utf-8">', '<meta charset="utf-8">\n' + NOINDEX)
home = re.sub(r"<title>.*?</title>", "<title>Homepage on design system v2 (preview) | lumic</title>", home, count=1, flags=re.S)
write("home/index.html", home)

# ---- v2 sample dashboard and component sheet ----
for src, rel in (("sample-dashboard.html", "dashboard/index.html"), ("components.html", "components/index.html")):
    h = (V2 / src).read_text(encoding="utf-8")
    h = swap(h, 'href="tokens.css"', 'href="/design-v2/tokens.css"')
    h = swap(h, 'href="components.css"', 'href="/design-v2/components.css"')
    h = h.replace('href="./"', 'href="/design-v2/"')
    write(rel, h)

# ---- today's dashboard look, same example data (no client names or figures) ----
(OUT / "dashboard-current").mkdir(parents=True, exist_ok=True)
dcss = re.sub(r"/\*.*?\*/", "", (CANON / "dashboard.css").read_text(encoding="utf-8"), flags=re.S)   # comments name the client
(OUT / "dashboard-current" / "dashboard.css").write_text(dcss, encoding="utf-8", newline="\n")
d = (CANON / "index.html").read_text(encoding="utf-8")
d = re.sub(r"<!--\s*CANONICAL UI MOCKUP.*?flagged with <!-- component: \.\.\. --> comments\.\s*-->", "", d, flags=re.S)  # header comment nests a comment
d = re.sub(r"<!--.*?-->", "", d, flags=re.S)
SUBS = [
    ("<title>Sealers — Canonical UI Mockup</title>", "<title>Purchasing overview · Example Co · today's dashboard look</title>\n" + NOINDEX),
    ("Sealers Inc.", "Example Co"),
    ("MTD Spend", "Spend"), ("$284,310", "$219,000"), ("6.2%", "6%"),
    ("$512,400 committed", "$510,000 committed"), ('<div class="kpi-value">37</div>', '<div class="kpi-value">24</div>'), ("$1.84M", "$1.8M"), ("2.1%", "2%"),
    ("Avg landed cost", "Items below reorder"), ('<div class="kpi-value">+1.4%</div>', '<div class="kpi-value">3</div>'), ("trailing 90 days", "today"),
    ("<b>Palmer Holland</b> price up <span class=\"n\">8%</span>", "<b>Harbor Packaging</b> price up <span class=\"n\">8%</span>"),
    ("<b>VI import</b> ran clean · 41 lines", "<b>Bill import</b> ran clean · 40 lines"),
    ("Updated: 2026-07-07 10:00:49", "Updated: 10:00 AM"),
]
for o, n in SUBS:
    assert o in d, o
    d = d.replace(o, n)
d = d.replace('<button class="on">SEA</button><button>ABC</button>', '<button class="on">Example Co</button><button>Example West</button>')
VENDORS = [("DeVan Sealants", "Northline Supply"), ("Palmer Holland", "Harbor Packaging"), ("US Aggregates", "Riverside Materials"),
           ("Active Minerals", "Summit Chemical"), ("IMCD", "Oakline Resins"), ("Clariant", "Cedar Labs"), ("MCC", "Pine Freight")]
for o, n in VENDORS:
    d = d.replace(o, n)
FIG = [("$64,180", "$64,000"), ("$49,540", "$50,000"), ("$40,120", "$40,000"), ("$27,300", "$27,000"), ("$16,870", "$17,000")]
for o, n in FIG:
    d = swap(d, o, n)
# spend table rows: same example rows as the v2 sample
rows = [("Northline Supply", "64,000", "60,000", '<td class="num neg">(4,000)</td>', "up", "+9%", "4"),
        ("Harbor Packaging", "50,000", "52,000", '<td class="num">2,000</td>', "up", "+14%", "6"),
        ("Riverside Materials", "40,000", "38,000", '<td class="num neg">(2,000)</td>', "down", "-3%", "5"),
        ("Summit Chemical", "27,000", "30,000", '<td class="num">3,000</td>', "flat", "+1%", "3"),
        ("Oakline Resins", "17,000", "18,000", '<td class="num">1,000</td>', "down", "-8%", "3"),
        ("Cedar Labs", "12,000", "11,000", '<td class="num neg">(1,000)</td>', "up", "+5%", "2"),
        ("Pine Freight", "9,000", "12,000", '<td class="num">3,000</td>', "flat", "0%", "1")]
body = "\n".join(f'            <tr><td class="name sticky-left">{v}</td><td class="num">{s}</td><td class="num">{b}</td>{var}'
                 f'<td class="num"><span class="pct-pill {k}">{p}</span></td><td class="num">{o}</td></tr>' for v, s, b, var, k, p, o in rows)
d = re.sub(r'(<table id="spendTable">.*?<tbody>\s*).*?(\s*</tbody>)', lambda m: m.group(1) + body.strip() + m.group(2), d, count=1, flags=re.S)
queue = [("Northline Supply", "Pigment, white", "1,500", "1.50", "2,250", "Dec 28", "ready", "Ready"),
         ("Harbor Packaging", "Carton, medium", "4,000", "0.80", "3,200", "Jan 2", "ready", "Ready"),
         ("Riverside Materials", "Limestone, fine", "40,000", "0.05", "2,000", "Dec 30", "draft", "Draft"),
         ("Summit Chemical", "Clay, fine", "8,000", "0.30", "2,400", "Jan 5", "draft", "Draft"),
         ("Oakline Resins", "Resin, hot-melt", "3,000", "2.00", "6,000", "Jan 1", "hold", "On hold"),
         ("Cedar Labs", "UV stabilizer", "600", "8.50", "5,100", "Jan 8", "sent", "Sent")]
qbody = "\n".join(f'            <tr><td class="name sticky-left">{v}</td><td>{i}</td><td class="num">{q}</td><td class="num">{u}</td><td class="num">{t}</td>'
                  f'<td>{dd}</td><td><span class="status-pill {k}">{s}</span></td><td></td></tr>' for v, i, q, u, t, dd, k, s in queue)
d = re.sub(r'(<section class="page" id="workflow">.*?<tbody>\s*).*?(\s*</tbody>)', lambda m: m.group(1) + qbody.strip() + m.group(2), d, count=1, flags=re.S)
d = re.sub(r'<div class="hint">Minimal toolbar.*?</div>', '<div class="hint">Example data.</div>', d, flags=re.S)
d = swap(d, "const data=[212,224,231,246,239,258,271,265,279,288,276,284];", "const data=[185,190,196,204,200,209,216,212,221,226,219,224];")
write("dashboard-current/index.html", d)

leak = re.findall(r"(?i)sealers|mgx|jolt|warson|devan|palmer|imcd|clariant|exolit|sage", (OUT / "dashboard-current/index.html").read_text(encoding="utf-8") + dcss)
assert not leak, leak
print("design-v2 preview written to", OUT)
