"""Property-based regression tests for scripts/qa.py (LO-10).

No real network and no real browser: playwright is replaced by a fake module in sys.modules, urllib.request.urlopen
is replaced by a fake CDN that refuses the default urllib agent, and socket connects raise.
"""
import contextlib
import hashlib
import importlib
import io
import re
import socket
import sys
import types
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from hypothesis import given, settings, strategies as st

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"


def test_print_urls_match_webp_content():
    root = SCRIPTS.parent
    public = root / "public"
    prints = {"riverfront-720", "riverfront-1200", "bridge", "map", "busch-stadium"}
    expected = {name: hashlib.sha256((public / "img" / f"{name}.webp").read_bytes()).hexdigest()[:8]
                for name in prints}
    pattern = re.compile(r"/img/([\w-]+)\.webp([^\s\"'<>),]*)")
    seen = set()
    for folder in (public, root / "docs"):
        for path in folder.rglob("*"):
            if path.suffix not in {".html", ".css", ".md", ".txt", ".xml", ".jsonld", ".js", ".json"}:
                continue
            for name, query in pattern.findall(path.read_text(encoding="utf-8")):
                if name in prints:
                    assert query == "?v=" + expected[name], (path, name, query)
                    if public in path.parents:
                        seen.add(name)
    assert seen == prints


def test_stadium_print_is_exclusive_to_st_louis_consulting():
    public = SCRIPTS.parent / "public"
    asset = public / "img" / "busch-stadium.webp"
    assert asset.is_file()
    css = (public / "site.css").read_text(encoding="utf-8")
    assert re.search(r'\[data-print="busch"\]::after\s*\{[^}]*' + re.escape("/img/" + asset.name), css)
    pages = [p.relative_to(public).as_posix() for p in public.rglob("*.html")
             if 'data-print="busch"' in p.read_text(encoding="utf-8")]
    assert pages == ["st-louis/ai-consulting/index.html"]


def _load_qa():
    """Import scripts/qa.py without running main() (guarded by __name__) and without a CLI base url from pytest's argv."""
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    saved = sys.argv
    sys.argv = ["qa.py"]
    try:
        return importlib.import_module("qa")
    finally:
        sys.argv = saved


qa = _load_qa()


def test_footer_contact_policy():
    public = SCRIPTS.parent / "public"
    assert 'id="contact"' in (public / "index.html").read_text(encoding="utf-8")
    for page in public.rglob("*.html"):
        doc = page.read_text(encoding="utf-8")
        for footer in re.findall(r"<footer\b.*?</footer>", doc, re.S):
            hrefs = re.findall(r'<a\b[^>]*href="([^"]+)"[^>]*>\s*Contact\s*</a>', footer)
            if page == public / "lumi" / "index.html":
                assert not hrefs and not re.search(r'<form\b|href="(?:tel:|mailto:|[^"]*#contact)', doc, re.I)
            else:
                assert hrefs == ["/#contact"], page


def test_pricing_hero_summarizes_both_rates_before_the_terms():
    doc = (SCRIPTS.parent / "public/pricing/index.html").read_text(encoding="utf-8")
    hero, figures = re.findall(r"<section\b.*?</section>", doc.split("<main", 1)[1], re.S)[:2]
    paragraphs = re.findall(r"<p\b[^>]*>(.*?)</p>", hero, re.S)
    assert len(paragraphs) == 1
    assert all(value in paragraphs[0] for value in ("$1,500", "$250", "$5,000", "Managed AI"))
    assert 'id="on-site-review"' in figures
    for terms in (qa.ONSITE, qa.BILLING):
        assert terms not in hero and terms in figures


FAKE_HOST = "https://example.test"

_segment = st.text(alphabet="abcdefghijklmnopqrstuvwxyz0123456789-", min_size=1, max_size=12)
_ext = st.sampled_from(["mp4", "webm", "jpg", "png", "webp", "vtt"])
media_url = st.builds(lambda parts, ext: FAKE_HOST + "/" + "/".join(parts) + "." + ext,
                      st.lists(_segment, min_size=1, max_size=3), _ext)
media_urls = st.lists(media_url, min_size=1, max_size=8, unique=True)


@given(path=st.sampled_from(tuple(qa.CATALOGS)), data=st.data())
def test_systems_catalog_rejects_missing_reordered_or_mislinked_items(path, data):
    rows = qa.expected_catalog(path)
    assert rows[0] == ["Paylocity", []]
    assert not qa.check_catalog(path, rows, 1)
    assert qa.check_catalog(path, rows, 2)
    i = data.draw(st.integers(0, len(rows) - 1))
    assert qa.check_catalog(path, rows[:i] + rows[i + 1:], 1)
    assert qa.check_catalog(path, rows[:i] + [rows[i]] + rows[i:], 1)
    assert qa.check_catalog(path, rows[1:] + rows[:1], 1)
    rows[i][1] = ["/pricing/"]
    assert qa.check_catalog(path, rows, 1)


def test_review_and_build_terms():
    assert qa.ONSITE.startswith("On-site work $1,500/day, credited toward phase one.")
    assert "Greater St. Louis" in qa.ONSITE
    assert "also pay for travel" in qa.ONSITE
    assert "The day fee counts toward the build, but travel doesn’t." in qa.ONSITE
    assert "bills the build at its own rate" in qa.BILLING
    assert "Once the software is live, the retainer is the monthly fee" in qa.BILLING
    assert not qa.check_terms("page", "\n".join(qa.STEP_PRICE_LINES))
    assert qa.check_terms("page", qa.ONSITE.partition(".")[0] + ".")
    assert qa.check_terms("page", qa.MONTHLY)
    assert qa.check_terms("page", "{{billing}}")


class _Resp:
    status = 200
    headers = {}

    def read(self):
        return b""


def _fake_cdn(calls):
    """A CDN that 403s a missing or Python-urllib User-Agent (as Cloudflare did) and 200s a browser-like one."""
    def urlopen(req, *a, **k):
        url = req.full_url if isinstance(req, urllib.request.Request) else str(req)
        if not url.startswith(FAKE_HOST + "/"):
            raise AssertionError(f"unexpected network request in test: {url}")
        ua = req.get_header("User-agent") if isinstance(req, urllib.request.Request) else None
        calls.append((url, ua))
        if not ua or ua.startswith("Python-urllib"):
            raise urllib.error.HTTPError(url, 403, "Forbidden", {}, None)
        return _Resp()
    return urlopen


def _no_socket(*a, **k):
    raise AssertionError("real network access attempted in test")


class FakePage:
    """Answers qa.py's page.evaluate() calls by recognising each script; unknown scripts fail the test loudly."""

    def __init__(self, media, links=()):
        self.media, self.links = list(media), list(links)
        self.keyboard = types.SimpleNamespace(press=lambda *a, **k: None)

    def goto(self, *a, **k):
        pass

    def wait_for_timeout(self, *a):
        pass

    def click(self, *a, **k):
        pass

    def close(self):
        pass

    def query_selector(self, *a):
        return None

    def get_attribute(self, *a):
        return "true"

    def evaluate(self, js):
        if "querySelector('video, .fp, dialog.lb')" in js:  # delta 4: no film player anywhere
            return False
        if "querySelectorAll('img[src]')" in js:  # check_pages and main: page images
            return list(self.media)
        if "main > section" in js:  # check_pages: the home section ids
            return []
        if "a[href^=\\\"/\\\"]" in js or 'a[href^="/"]' in js:  # check_pages: internal links
            return list(self.links)
        if "scrollWidth" in js:
            return [1000, 1000]
        if "a[href^=" in js:
            return []
        if "[data-systems-list]').length" in js:
            return 0
        if "data-systems-list" in js:
            return ["", [], "", 1]
        if "getElementById('sources').open" in js:
            return [True, 300, 20, True]
        if "querySelectorAll('h1').length" in js:
            return 1
        if "innerText" in js or "textContent" in js:
            return ""
        if "scrollIntoView" in js or "scrollTo" in js:
            return None
        raise AssertionError(f"FakePage: unexpected script {js[:80]!r}")


def _fake_playwright(page):
    browser = types.SimpleNamespace(new_page=lambda **k: page, close=lambda: None)

    class _P:
        chromium = types.SimpleNamespace(launch=lambda **k: browser)

    class _Ctx:
        def __enter__(self):
            return _P()

        def __exit__(self, *a):
            return False

    sync_api = types.ModuleType("playwright.sync_api")
    sync_api.sync_playwright = lambda: _Ctx()
    pkg = types.ModuleType("playwright")
    pkg.sync_api = sync_api
    return pkg, sync_api


def _offline(mp, calls):
    mp.setattr(urllib.request, "urlopen", _fake_cdn(calls))
    mp.setattr(socket, "create_connection", _no_socket)
    mp.setattr(socket.socket, "connect", _no_socket)
    mp.setattr(qa, "BASE", FAKE_HOST)


@settings(max_examples=50, deadline=None)
@given(media=media_urls)
def test_main_media_head_checks_send_browser_user_agent(media):
    """f86477a: for all media URLs QA's main() HEAD-checks, the request carries a browser-like User-Agent, so a
    reachable file (on a CDN that 403s urllib's default agent) is never reported as a media failure."""
    calls = []
    page = FakePage(media)
    pkg, sync_api = _fake_playwright(page)
    with pytest.MonkeyPatch.context() as mp:
        _offline(mp, calls)
        mp.setitem(sys.modules, "playwright", pkg)
        mp.setitem(sys.modules, "playwright.sync_api", sync_api)
        mp.setattr(qa, "check_pages", lambda b: [])  # the inner-page pass is covered by the next test
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), pytest.raises(SystemExit):
            qa.main()
        out = buf.getvalue()
    checked = {u for u, _ in calls}
    assert set(media) <= checked
    assert all(ua and not ua.startswith("Python-urllib") for _, ua in calls)
    media_fails = [line for line in out.splitlines() if line.startswith("media ")]
    assert media_fails == []


@settings(max_examples=50, deadline=None)
@given(media=media_urls, links=st.lists(_segment, max_size=4, unique=True))
def test_check_pages_media_head_checks_send_browser_user_agent(media, links):
    """f86477a: for all media (and internal link) URLs QA's check_pages() HEAD-checks on an inner page, the request
    carries a browser-like User-Agent, so a reachable file yields 200 and no failure names it."""
    calls = []
    link_urls = [f"{FAKE_HOST}/{s}/" for s in links]
    page = FakePage(media, link_urls)
    browser = types.SimpleNamespace(new_page=lambda **k: page)
    fake_page_cfg = {"id": "acme-test", "path": "/acme-test/", "title": "ACME-TEST page"}
    cfg = dict(qa.CFG, pages=[fake_page_cfg])
    with pytest.MonkeyPatch.context() as mp:
        _offline(mp, calls)
        mp.setattr(qa, "BASE", "http://127.0.0.1:9")  # a local base: the redirect pass (opener) is skipped
        mp.setattr(qa, "CFG", cfg)
        mp.setattr(qa, "check_phase5", lambda b: [])
        mp.setattr(qa, "check_geo", lambda b: [])
        mp.setattr(qa, "check_faq_rules", lambda b: [])
        mp.setattr(qa, "content_checks", lambda *a, **k: [])
        mp.setattr(qa, "fetch", lambda url, method="GET": (200, "<html></html>"))
        fails = qa.check_pages(browser)
    targets = set(media) | set(link_urls)
    assert targets <= {u for u, _ in calls}
    assert all(ua and not ua.startswith("Python-urllib") for _, ua in calls)
    assert [f for f in fails if any(f"{u}:" in f for u in targets)] == []
