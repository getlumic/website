"""Property-based regression tests for scripts/qa.py (LO-10).

No real network and no real browser: playwright is replaced by a fake module in sys.modules, urllib.request.urlopen
is replaced by a fake CDN that refuses the default urllib agent, and socket connects raise.
"""
import contextlib
import importlib
import io
import socket
import sys
import types
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from hypothesis import given, settings, strategies as st

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"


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

FAKE_HOST = "https://example.test"

_segment = st.text(alphabet="abcdefghijklmnopqrstuvwxyz0123456789-", min_size=1, max_size=12)
_ext = st.sampled_from(["mp4", "webm", "jpg", "png", "webp", "vtt"])
media_url = st.builds(lambda parts, ext: FAKE_HOST + "/" + "/".join(parts) + "." + ext,
                      st.lists(_segment, min_size=1, max_size=3), _ext)
media_urls = st.lists(media_url, min_size=1, max_size=8, unique=True)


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

    def __init__(self, media, films, links=()):
        self.media, self.films, self.links = list(media), list(films), list(links)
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
        if "video source, video[poster], img[src]" in js:  # check_pages: per-page media
            return list(self.media)
        if "a[href^=\\\"/\\\"]" in js or 'a[href^="/"]' in js:  # check_pages: internal links
            return list(self.links)
        if "video source, video[poster]" in js:  # main: home media
            return list(self.media)
        if "video[data-poster]" in js:
            return []
        if "#films .pfilms a" in js:
            return list(self.films)
        if ".fp')" in js:
            return []
        if "scrollWidth" in js:
            return [1000, 1000]
        if "a[href^=" in js:
            return []
        if "[data-systems-list]').length" in js:
            return 0
        if "data-systems-list" in js:
            return ["", [], "", 1]
        if "-vertical" in js:
            return False
        if "filmVideo" in js:
            return [True, True, False, 4]
        if "getElementById('sources').open" in js:
            return [True, 300, 20, True]
        if "getElementById('films').open" in js:
            return True
        if "getElementById('film').open" in js:
            return False
        if "v.readyState, v.paused, v.muted, v.currentTime" in js:
            return [4, False, True, 1.0]
        if "!v.paused && !v.muted" in js:
            return 0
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
@given(media=media_urls, films=media_urls)
def test_main_media_head_checks_send_browser_user_agent(media, films):
    """f86477a: for all media URLs QA's main() HEAD-checks, the request carries a browser-like User-Agent, so a
    reachable file (on a CDN that 403s urllib's default agent) is never reported as a media failure."""
    calls = []
    page = FakePage(media, films)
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
    assert set(media) | set(films) <= checked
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
    page = FakePage(media, [], link_urls)
    browser = types.SimpleNamespace(new_page=lambda **k: page)
    fake_page_cfg = {"id": "acme-test", "path": "/acme-test/", "title": "ACME-TEST page", "films": []}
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
