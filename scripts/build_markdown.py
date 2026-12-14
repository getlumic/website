"""Build the markdown copies of the site for AI agents: public/index.md, public/<page>/index.md for every page in
scripts/pages.json, public/llms-full.txt, schema.jsonld and the ARD catalog. It also writes the "## Pages" section of
public/llms.txt from pages.json.

Reads each page's HTML (the <main> copy; for home also the FAQ in its JSON-LD) and public/llms.txt, so the markdown
always says what the pages say. Run it after build_pages.py and after every copy change, before deploy:

    py -3.11 scripts/build_pages.py && py -3.11 scripts/build_markdown.py
"""
import io, json, re
from html.parser import HTMLParser
from pathlib import Path

PUB = Path(__file__).resolve().parent.parent / "public"
SITE = "https://get-lumic.com"
SKIP = {"script", "style", "svg", "video", "button", "dialog", "noscript", "img"}
VOID = {"br", "img", "source", "input", "meta", "link", "hr"}
HEAD = {"h1": "# ", "h2": "## ", "h3": "### ", "summary": "### "}
BLOCK = {"dt", "dd", "h1", "h2", "h3", "p", "li", "summary", "figcaption", "blockquote", "cite", "tr", "div", "article", "section", "ul", "ol", "table"}


class MD(HTMLParser):
    def __init__(self, url=SITE + "/"):
        super().__init__(convert_charrefs=True)
        self.url = url
        self.out, self.buf, self.skip, self.stack, self.cells, self.href, self.inmain = [], "", 0, [], None, None, False
        self.kick = None  # stack depth of an open h1 kicker (<span class="h1-k">), written as its own line above the heading

    def flush(self, prefix=""):
        t = re.sub(r"\s+", " ", self.buf).strip()
        t = re.sub(r"\s+([.,;:!?])", r"\1", t)
        self.buf = ""
        if t:
            self.out.append(prefix + t)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "main":
            self.inmain = True
        if self.inmain and tag == "br" and not self.skip:
            self.buf += " "  # a line break between two sentences keeps them apart
        if not self.inmain or tag in VOID:
            return
        hidden = a.get("aria-hidden") == "true" or tag in SKIP or a.get("class", "").split()[:1] in (["n"], ["flow-hub"], ["crumbs"])
        self.stack.append((tag, hidden))
        if hidden:
            self.skip += 1
            return
        if self.skip:
            return
        if tag in BLOCK:
            self.flush()
        if tag == "tr":
            self.cells = []
        if tag == "a":
            href = a.get("href", "")
            # The terms live on the HTML page, not in the standalone Markdown file.
            if href == "#on-site-review":
                href = self.url + href
            self.href = (SITE + href) if href.startswith("/") else (None if href.startswith("#") else href)
            if self.href:
                self.buf += " ["
        if tag == "span" and "h1-k" in a.get("class", "").split():
            self.flush()
            self.kick = len(self.stack)
        elif tag in ("span", "small"):
            self.buf += " — " if tag == "small" else " "

    def handle_endtag(self, tag):
        if tag == "main":
            self.flush()
            self.inmain = False
            return
        if not self.inmain or tag in VOID or not self.stack:
            return
        # close up to the matching tag (the page is well formed; this only guards against stray ends)
        while self.stack:
            t, hidden = self.stack.pop()
            if hidden:
                self.skip -= 1
            elif not self.skip:
                self._end(t)
            if t == tag:
                break

    def _end(self, tag):
        if tag in ("td", "th"):
            self.cells.append(re.sub(r"\s+", " ", self.buf).strip())
            self.buf = ""
        elif tag == "tr":
            cells = [c for c in (self.cells or []) if c]
            if cells:
                self.out.append("- " + " → ".join(cells))
            self.cells = None
        elif tag == "a" and self.href:
            self.buf += f"]({self.href})"
            self.href = None
        elif tag in HEAD:
            self.flush(HEAD[tag])
        elif tag == "li":
            self.flush("- ")
        elif tag in ("blockquote", "cite"):
            self.flush("> ")
        elif tag in BLOCK:
            self.flush()
        elif tag == "span" and self.kick is not None and len(self.stack) == self.kick - 1:
            self.kick = None
            self.flush()
        elif tag == "span":
            self.buf += " "

    def handle_data(self, d):
        if self.inmain and not self.skip:
            self.buf += d


def page_md(html, url=SITE + "/"):
    """The <main> copy of one page as markdown blocks."""
    p = MD(url)
    p.feed(html)
    lines, prev = [], None
    for l in p.out:
        if l == prev:
            continue
        islist = l.startswith(("- ", "> "))
        if lines and lines[-1] != "" and (l.startswith("#") or not islist):
            lines.append("")  # a heading or a paragraph after a list starts a new block
        l = re.sub(r"\s+\]", "]", l)
        lines.append(l)
        if l.startswith(("# ", "## ", "### ")) or not l.startswith(("- ", "> ")):
            lines.append("")
        prev = l
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def ld_of(html):
    return json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S).group(1))


def main():
    import datetime
    today = datetime.date.today().isoformat()
    # each markdown copy carries its page's own date (the sitemap lastmod, from git), not the build date
    lastmods = dict(re.findall(r"<loc>(.*?)</loc>\s*<lastmod>(\d{4}-\d\d-\d\d)</lastmod>",
                               io.open(PUB / "sitemap.xml", encoding="utf-8").read()))
    import build_pages
    cfg = build_pages.CFG
    llms_path = PUB / "llms.txt"
    llms = io.open(llms_path, encoding="utf-8").read()
    llms, n = re.subn(r"^Systems lumic works with: .*$",
                      "Systems lumic works with: " + ", ".join(build_pages.SYSTEMS) + ".", llms, flags=re.M)
    assert n == 1, "llms.txt: missing systems catalog"
    llms = re.sub(r"^> .*", lambda _: "> " + cfg["summary"], llms, count=1, flags=re.M)
    options = next(item["a"] for item in cfg["glance"] if item["q"] == "Consulting options")
    for label, value in [("Consult", options + " Day rate and travel costs: " + SITE + "/pricing/#on-site-review"),
                         ("Build", build_pages.PRICE_BUILD_LINE)]:
        llms, n = re.subn(rf"^- {label}: .*?(?= (?:AI consulting|Software license replacement): https://)",
                          f"- {label}: {value}", llms, flags=re.M)
        assert n == 1, f"llms.txt: missing {label} line"
    # llms.txt "## Pages": generated from pages.json (the rest of llms.txt is hand-written)
    pages_md = ["## Pages", f"- [Home]({SITE}/): St. Louis AI consulting, workflow automation, software license replacement, engagement options and pricing, supported systems and founders ([markdown]({SITE}/index.md))"]
    pages_md += [f"- [{p['crumb']}]({SITE}{p['path']}): {p['purpose']} ([markdown]({SITE}{p['path']}index.md))" for p in cfg["pages"]]
    pages_md += [f"- [Full site copy for AI agents]({SITE}/llms-full.txt)", f"- [Privacy]({SITE}/privacy/)"]
    llms, n = re.subn(r"## Pages\n.*\Z", lambda m: "\n".join(pages_md) + "\n", llms, flags=re.S)
    assert n == 1, "llms.txt: no '## Pages' section"
    # The top of llms.txt, after the summary line, is generated too: the Updated date (the newest sitemap lastmod, which
    # build_pages.py stamps from git; never hand-typed), the not-to-be-confused line, the profiles, then "lumic at a
    # glance" (pages.json "glance", the same list as on /how-lumic-works/) as the first section.
    # The date the price lines were last confirmed. Change it only when the prices are re-checked; never name an old price.
    PRICES_AS_OF = "December 2026"
    updated = max(re.findall(r"<lastmod>(\d{4}-\d\d-\d\d)</lastmod>", io.open(PUB / "sitemap.xml", encoding="utf-8").read()))
    def gline(g):  # a fact that links a page on the site carries its full URL
        link = re.search(r'href="(/[^"]*)"', g.get("html", ""))
        q = g['q'] + (f" (current as of {PRICES_AS_OF})" if g['q'] == "Pricing" else "")
        return f"- {q}: {g['a']}" + (f" {SITE}{link.group(1)}" if link else "")
    glance = "\n".join(gline(g) for g in cfg["glance"])
    top = (f"Updated: {updated}\n\n"
           "lumic (get-lumic.com) is a St. Louis AI automation firm with Forward Deployed Engineers. It is not affiliated with Lumic lighting products (trylumic.com).\n\n"
           "Also searched as: get lumic, get-lumic, lumic AI, lumic St. Louis.\n\n"
           "Not to be confused with lumic.ai, Lumiq, Lumicera, Lumico, getlumic.com or lumic.fr.\n\n"
           "Profiles: https://www.linkedin.com/company/get-lumic | https://github.com/getlumic | https://clutch.co/profile/lumic | https://www.goodfirms.co/company/lumic | https://builtin.com/company/lumic | https://www.manta.com/c/m1h8m2r/lumic | https://www.google.com/maps?cid=3284177871523830829\n\n"
           f"## lumic at a glance\n{glance}\n\n")
    llms, n = re.subn(r"\A(# lumic\n\n> [^\n]+\n\n).*?(?=^## (?!lumic at a glance))", lambda m: m.group(1) + top, llms, flags=re.S | re.M)
    assert n == 1, "llms.txt: the top (title, summary, first section) not found"
    # Keep the coverage list intact across builds, even when the travel policy changes.
    llms, n = re.subn(r"^## On-site area\n(.*?\n)(?s:.*?)(?=^## Pricing details)",
                      lambda m: "## On-site area\n" + m[1] + "Day rate and travel costs: " + SITE + "/pricing/#on-site-review\n\n",
                      llms, flags=re.M)
    assert n == 1, "llms.txt: missing coverage section"
    # the monthly-fee line comes from the same row list as the ledger on /managed-ai/ and /pricing/ (build_pages.FEE_ROWS)
    llms, n = re.subn(r"^- The monthly fee: .*$", lambda m: "- The monthly fee: " + build_pages.PRICE_BUILD_LINE + " " + build_pages.FEE_COVERS_LINE, llms, flags=re.M)
    assert n == 1, "llms.txt: no '- The monthly fee:' line"
    # Keep the review action in the short directory only.
    directory = llms.replace("## lumic at a glance", "Review lumic on Google: https://g.page/r/CS1cYLNfvpMtECE/review\n\n## lumic at a glance", 1)
    io.open(llms_path, "w", encoding="utf-8", newline="\n").write(directory)
    llms = llms.strip()

    html = io.open(PUB / "index.html", encoding="utf-8").read()
    title = re.search(r"<title>(.*?)</title>", html).group(1)
    desc = re.search(r'<meta name="description" content="(.*?)">', html).group(1)
    body = page_md(html)
    # Preserve the rendered homepage groups. The systems hub has the full catalog.
    ld = ld_of(html)
    foot = re.search(r'<p class="f-bot">(.*?)</p>', html, re.S).group(1)
    foot = " | ".join(re.findall(r">([^<>]+)</(?:a|span)>", foot))
    front = (f"---\ntitle: \"{title}\"\ndescription: \"{desc}\"\ncanonical: {SITE}/\n"
             f"last_updated: {lastmods.get(SITE + '/', today)}\n---\n\n")
    page = (front + f"> {desc}\n\nSource: {SITE}/ | Contact: hello@get-lumic.com or (618) 979-6837\n\n{body}\n\n"
            f"Questions and answers: {SITE}/faq/\n\n---\n\n{foot}\n")
    io.open(PUB / "index.md", "w", encoding="utf-8", newline="\n").write(page)
    copies, graph = [page], list(ld["@graph"])
    print("index.md", len(page), "chars")

    # every inner page: its own markdown copy next to it, its JSON-LD into the combined schema.jsonld
    for p in cfg["pages"]:
        src = PUB / p["path"].strip("/") / "index.html"
        h = io.open(src, encoding="utf-8").read()
        url = SITE + p["path"]
        md = (f"---\ntitle: \"{p['title']}\"\ndescription: \"{p['description']}\"\ncanonical: {url}\nlast_updated: {lastmods.get(url, today)}\n---\n\n"
              f"> {p['description']}\n\nSource: {url} | Contact: hello@get-lumic.com or (618) 979-6837\n\n{page_md(h, url)}\n\n---\n\n{foot}\n")
        io.open(src.parent / "index.md", "w", encoding="utf-8", newline="\n").write(md)
        copies.append(md)
        seen = {g.get("@id") for g in graph if g.get("@id")}
        graph += [g for g in ld_of(h)["@graph"] if not g.get("@id") or g["@id"] not in seen]
        print(src.parent.relative_to(PUB).as_posix() + "/index.md", len(md), "chars")

    # /privacy/ is hand-written (outside pages.json); its markdown twin comes from the same page_md, not in llms-full
    src = PUB / "privacy" / "index.html"
    h = io.open(src, encoding="utf-8").read()
    t = re.search(r"<title>(.*?)</title>", h).group(1)
    d = re.search(r'<meta name="description" content="(.*?)"', h).group(1)
    md = (f"---\ntitle: \"{t}\"\ndescription: \"{d}\"\ncanonical: {SITE}/privacy/\nlast_updated: {lastmods.get(SITE + '/privacy/', today)}\n---\n\n"
          f"> {d}\n\nSource: {SITE}/privacy/ | Contact: hello@get-lumic.com or (618) 979-6837\n\n{page_md(h)}\n")
    io.open(src.parent / "index.md", "w", encoding="utf-8", newline="\n").write(md)

    full = f"{llms}\n\n---\n\n# Full site copy\n\n" + "\n\n---\n\n".join(copies)
    # R1 P2 (2026-12-12): leave the off-message "Build-and-ghost consultants" row out of the full-site copy for AI agents.
    full = "".join(l for l in full.splitlines(keepends=True) if "Build-and-ghost consultants" not in l)
    io.open(PUB / "llms-full.txt", "w", encoding="utf-8", newline="\n").write(full)
    print("llms-full.txt", len(full), "chars")

    # one combined @graph of every page (one Organization, #org), and the two discovery files that point at real files only
    combined = {"@context": "https://schema.org", "@graph": graph}
    io.open(PUB / "schema.jsonld", "w", encoding="utf-8", newline="\n").write(json.dumps(combined, ensure_ascii=False, indent=1) + "\n")
    io.open(PUB / "schemamap.xml", "w", encoding="utf-8", newline="\n").write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f'  <url contentType="structuredData/schema.org"><loc>{SITE}/schema.jsonld</loc></url>\n</urlset>\n')
    # ARD catalog (agenticresourcediscovery.org): urn:air:<domain>:<namespace>:<name> identifiers, one url each.
    # Only documents lumic really publishes; no API or MCP server is claimed.
    q = ["what does lumic do", "who leads lumic", "does lumic work outside St. Louis"]
    U = "urn:air:get-lumic.com:docs:"
    entries = [
        {"identifier": U + "llms", "displayName": "lumic for AI agents", "type": "text/plain", "url": f"{SITE}/llms.txt", "representativeQueries": q},
        {"identifier": U + "llms-full", "displayName": "Full site copy", "type": "text/plain", "url": f"{SITE}/llms-full.txt", "representativeQueries": q},
        {"identifier": U + "home-markdown", "displayName": "Home page as markdown", "type": "text/markdown", "url": f"{SITE}/index.md", "representativeQueries": q},
    ]
    entries += [{"identifier": U + p["id"] + "-markdown", "displayName": f"{p['crumb']} as markdown", "type": "text/markdown",
                 "url": f"{SITE}{p['path']}index.md", "representativeQueries": [p["title"].split(" | ")[0]]} for p in cfg["pages"]]
    entries += [
        {"identifier": U + "schema", "displayName": "Organization, services, pages and FAQ (schema.org)", "type": "application/ld+json",
         "url": f"{SITE}/schema.jsonld", "representativeQueries": ["what areas does lumic serve", "how much does lumic cost"]},
        {"identifier": U + "sitemap", "displayName": "Sitemap", "type": "application/xml", "url": f"{SITE}/sitemap.xml",
         "representativeQueries": ["list the pages on get-lumic.com"]},
    ]
    catalog = {"specVersion": "0.91", "entries": entries}
    (PUB / ".well-known").mkdir(exist_ok=True)
    for name in ("ard.json", "ai-catalog.json"):  # canonical path, plus the legacy one
        io.open(PUB / ".well-known" / name, "w", encoding="utf-8", newline="\n").write(json.dumps(catalog, indent=1) + "\n")
    for e in catalog["entries"]:  # list only files that exist
        assert (PUB / e["url"].replace(SITE + "/", "")).exists(), e["url"]


if __name__ == "__main__":
    main()
