"""LO-10 property-based regression tests for src/worker.js (the get-lumic.com Cloudflare Worker).

The Worker is loaded in node: a fixture copies src/worker.js to a temp dir with its `cloudflare:email` import
replaced by a stub class, and tests/property/worker_harness.mjs drives its default export's fetch() with a mocked
env (ASSETS.fetch returns synthetic Responses; no network). Each Hypothesis example is a batch of requests sent to
one node process. Needs node (>= 18, for global Request/Response/ReadableStream); the module is skipped without it.
"""
import base64
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
WORKER_SRC = REPO / "src" / "worker.js"
HARNESS = HERE / "worker_harness.mjs"

NODE = shutil.which("node") or ("/usr/local/bin/node" if os.path.exists("/usr/local/bin/node") else None)
if NODE is None:
    pytest.skip("node is not installed; the Worker tests need it", allow_module_level=True)

APEX = "get-lumic.com"
# The Worker's media Cache-Control values (src/worker.js MEDIA_CACHE / IMMUTABLE).
MEDIA_CACHE = "public, max-age=86400"
IMMUTABLE = "public, max-age=31536000, immutable"
HASHED = re.compile(r"\.[0-9a-f]{8,}\.[a-z0-9]+$", re.I)
IMPORT_LINE = re.compile(r'^\s*import\s*\{\s*EmailMessage\s*\}\s*from\s*["\']cloudflare:email["\'];?\s*$', re.M)


@pytest.fixture(scope="module")
def run_worker(tmp_path_factory):
    """Return run(cases) -> results, running the batch through a stubbed copy of src/worker.js in node."""
    src = WORKER_SRC.read_text(encoding="utf-8")
    stubbed, n = IMPORT_LINE.subn("class EmailMessage { constructor(...a) { this.args = a; } }", src)
    assert n == 1, "expected exactly one `cloudflare:email` import line in src/worker.js"
    path = tmp_path_factory.mktemp("worker") / "worker.mjs"
    path.write_text(stubbed, encoding="utf-8")

    def run(cases):
        proc = subprocess.run(
            [NODE, str(HARNESS), str(path)],
            input=json.dumps(cases), capture_output=True, text=True, timeout=60,
        )
        assert proc.returncode == 0, proc.stderr
        results = json.loads(proc.stdout)
        assert len(results) == len(cases)
        for r in results:
            assert "error" not in r, r.get("error")
        return results

    return run


def b64(data):
    return base64.b64encode(data).decode("ascii")


def body(result):
    return base64.b64decode(result["body_b64"])


# --- 96813fd: byte-range requests on /video/* ------------------------------------------------------------------

def expected_range(kind, a, b, n):
    """Model of serveVideo's range resolution: (start, end) or None for 416."""
    if kind == "suffix":
        start, end = max(0, n - a), n - 1
    elif kind == "open":
        start, end = a, n - 1
    else:
        start, end = a, min(b, n - 1)
    if start >= n or start > end:
        return None
    return start, end


@st.composite
def video_case(draw):
    data = draw(st.binary(min_size=0, max_size=300))
    n = len(data)
    kind = draw(st.sampled_from(["closed", "open", "suffix"]))
    # Bounds anywhere in [0, N+20], biased toward the edges (N-1, N, N+1, huge) where clamping and 416 live.
    bound = st.one_of(st.integers(min_value=0, max_value=n + 20),
                      st.sampled_from(sorted({max(n - 1, 0), n, n + 1, 10**12})))
    a, b = draw(bound), draw(bound)
    if kind == "closed":
        header = f"bytes={a}-{b}"
    elif kind == "open":
        header = f"bytes={a}-"
    else:
        header = f"bytes=-{a}"
    if draw(st.booleans()):
        header = draw(st.sampled_from([" ", "  "])) + header + draw(st.sampled_from(["", " "]))  # the Worker trims
    name = draw(st.from_regex(r"[a-z0-9][a-z0-9-]{0,12}", fullmatch=True))
    case = {
        "url": f"https://{APEX}/video/{name}.mp4",
        "method": draw(st.sampled_from(["GET", "GET", "HEAD"])),
        "headers": {"Range": header},
        "asset": {
            "status": 200,
            "headers": {"Content-Type": "video/mp4"},
            "body_b64": b64(data),
            "chunks": draw(st.lists(st.integers(min_value=1, max_value=64), max_size=12)),
            "content_length": draw(st.booleans()),  # with and without a length on the asset response
        },
    }
    return case, data, (kind, a, b)


@settings(max_examples=60, deadline=None)
@given(st.lists(video_case(), min_size=1, max_size=15))
def test_video_range_requests_get_206_slices(run_worker, batch):
    """96813fd: for every file size N and Range bytes=a-b / a- / -k on /video/*, a satisfiable range gets 206 with
    Content-Range start-end/N, Content-Length end-start+1 and exactly file[start..end] (end clamped to N-1, a suffix
    -k is the last k bytes); an unsatisfiable one (start >= N or start > end) gets 416 with Content-Range */N.
    The asset fetch never sees the Range header (it would return the whole file)."""
    results = run_worker([c for c, _, _ in batch])
    for (case, data, (kind, a, b)), r in zip(batch, results):
        n = len(data)
        want = expected_range(kind, a, b, n)
        ctx = (case["headers"]["Range"], n, case["method"], r["status"], r["headers"].get("content-range"))
        assert len(r["asset_calls"]) == 1, ctx
        assert "range" not in r["asset_calls"][0]["headers"], ctx
        if want is None:
            assert r["status"] == 416, ctx
            assert r["headers"].get("content-range") == f"bytes */{n}", ctx
            assert body(r) == b"", ctx
            continue
        start, end = want
        assert r["status"] == 206, ctx
        assert r["headers"].get("content-range") == f"bytes {start}-{end}/{n}", ctx
        assert r["headers"].get("content-length") == str(end - start + 1), ctx
        assert r["headers"].get("accept-ranges") == "bytes", ctx
        if case["method"] == "HEAD":
            assert body(r) == b"", ctx
        else:
            assert body(r) == data[start:end + 1], ctx


@st.composite
def video_no_range_case(draw):
    data = draw(st.binary(min_size=1, max_size=200))
    header = draw(st.one_of(
        st.none(),
        st.just("bytes=-"),
        st.sampled_from(["bytes=1-2,4-5", "items=0-1", "bytes 0-1", "bytes=a-b", "bytes=0-1-2", ""]),
        st.from_regex(r"[a-z]{0,6}=?[0-9x]{0,3}", fullmatch=True).filter(lambda s: not re.fullmatch(r"bytes=\d*-\d*", s)),
    ))
    case = {
        "url": f"https://{APEX}/video/film.mp4",
        "headers": {} if header is None else {"Range": header},
        "asset": {"status": 200, "body_b64": b64(data),
                  "chunks": draw(st.lists(st.integers(min_value=1, max_value=50), max_size=6)),
                  "content_length": draw(st.booleans())},
    }
    return case, data


@settings(max_examples=30, deadline=None)
@given(st.lists(video_no_range_case(), min_size=1, max_size=10))
def test_video_without_usable_range_gets_whole_file(run_worker, batch):
    """96813fd: a /video/* GET with no Range header, or one the Worker does not parse (not bytes=<d*>-<d*>, or
    bytes=-), gets 200 with the whole file and Accept-Ranges: bytes (so the player knows to ask for ranges)."""
    results = run_worker([c for c, _ in batch])
    for (case, data), r in zip(batch, results):
        ctx = (case["headers"], len(data), r["status"])
        assert r["status"] == 200, ctx
        assert r["headers"].get("accept-ranges") == "bytes", ctx
        assert "content-range" not in r["headers"], ctx
        assert body(r) == data, ctx


# --- fcdd059: http and www redirect to https://get-lumic.com ----------------------------------------------------

SEGMENT = st.from_regex(r"[A-Za-z0-9_~-][A-Za-z0-9._~-]{0,10}", fullmatch=True).filter(lambda s: s not in (".", ".."))
PATH = st.builds(lambda segs, slash: "/" + "/".join(segs) + ("/" if slash and segs else ""),
                 st.lists(SEGMENT, max_size=4), st.booleans())
QUERY = st.one_of(
    st.just(""),
    st.lists(st.tuples(st.from_regex(r"[A-Za-z0-9_.~-]{1,8}", fullmatch=True),
                       st.from_regex(r"[A-Za-z0-9_.~-]{0,8}", fullmatch=True)), min_size=1, max_size=3)
    .map(lambda kv: "?" + "&".join(f"{k}={v}" for k, v in kv)),
)


@st.composite
def redirect_case(draw):
    scheme, host = draw(st.sampled_from([("http", APEX), ("http", "www." + APEX), ("https", "www." + APEX)]))
    path, query = draw(PATH), draw(QUERY)
    method = draw(st.sampled_from(["GET", "HEAD", "POST"]))
    return {"url": f"{scheme}://{host}{path}{query}", "method": method, "asset": {"status": 200}}, path + query


@settings(max_examples=60, deadline=None)
@given(st.lists(redirect_case(), min_size=1, max_size=20))
def test_http_and_www_redirect_to_https_apex(run_worker, batch):
    """fcdd059: for a request URL with host get-lumic.com or www.get-lumic.com that is not (https and the apex),
    the response is 301 with Location == 'https://get-lumic.com' + path + query (same path and query), before any
    asset fetch."""
    results = run_worker([c for c, _ in batch])
    for (case, pq), r in zip(batch, results):
        ctx = (case["url"], r["status"], r["headers"].get("location"))
        assert r["status"] == 301, ctx
        assert r["headers"].get("location") == f"https://{APEX}{pq}", ctx
        assert r["asset_calls"] == [], ctx


@settings(max_examples=30, deadline=None)
@given(st.lists(st.tuples(PATH, QUERY), min_size=1, max_size=15))
def test_https_apex_is_not_redirected(run_worker, batch):
    """fcdd059 (control): https://get-lumic.com requests are served, not redirected to themselves (no loop).
    Paths start with /p- so none is in the Worker's REDIRECTS map."""
    cases = [{"url": f"https://{APEX}/p-{path.lstrip('/')}{query}", "asset": {"status": 200}} for path, query in batch]
    for case, r in zip(cases, run_worker(cases)):
        assert r["status"] == 200, (case["url"], r["status"], r["headers"].get("location"))
        assert len(r["asset_calls"]) == 1


# --- fe6c4f9: no long media Cache-Control on /img/ error responses ----------------------------------------------

UPSTREAM_CACHE = [None, "public, max-age=0, must-revalidate", "no-store", "no-cache"]


@st.composite
def img_case(draw):
    name = draw(st.from_regex(r"[a-z][a-z0-9_-]{0,12}", fullmatch=True))
    if draw(st.booleans()):
        name += "." + draw(st.from_regex(r"[0-9a-f]{8,16}", fullmatch=True))  # content-hashed file name
    ext = draw(st.sampled_from(["webp", "png", "jpg", "svg", "avif"]))
    sub = draw(st.sampled_from(["", "team/", "a/b/"]))
    query = draw(st.sampled_from(["", "?v={h}", "?w=640", "?w=640&v={h}", "?v="]))
    query = query.format(h=draw(st.from_regex(r"[0-9a-f]{6,12}", fullmatch=True)))
    status = draw(st.one_of(st.sampled_from([200, 200, 204, 206, 304, 400, 403, 404, 404, 410, 500, 502, 503]),
                            st.integers(min_value=200, max_value=599)))
    upstream = draw(st.sampled_from(UPSTREAM_CACHE))
    headers = {"Content-Type": "image/webp"}
    if upstream:
        headers["Cache-Control"] = upstream
    path = f"/img/{sub}{name}.{ext}"
    case = {"url": f"https://{APEX}{path}{query}", "asset": {"status": status, "headers": headers, "body_b64": b64(b"x")}}
    versioned = bool(HASHED.search(path)) or query.startswith("?v=") or "&v=" in query
    return case, status, upstream, versioned


@settings(max_examples=60, deadline=None)
@given(st.lists(img_case(), min_size=1, max_size=20))
def test_img_errors_never_get_media_cache(run_worker, batch):
    """fe6c4f9: for every /img/ response, a status that is neither 2xx nor 304 never carries the Worker's media Cache-Control (a day,
    or a year immutable) - it keeps the asset's own header - while every 2xx and 304 does get it (a 304 replaces
    the headers the browser stored, so max-age=0 there would undo the long cache; 2026-12-25) (a year immutable for a
    content-hash file name or a ?v= query, else a day)."""
    results = run_worker([c for c, _, _, _ in batch])
    for (case, status, upstream, versioned), r in zip(batch, results):
        cc = r["headers"].get("cache-control")
        ctx = (case["url"], status, upstream, r["status"], cc)
        assert r["status"] == status, ctx
        if 200 <= status < 300 or status == 304:
            assert cc == (IMMUTABLE if versioned else MEDIA_CACHE), ctx
        else:
            assert cc == upstream, ctx
            assert cc not in (MEDIA_CACHE, IMMUTABLE), ctx
            assert "immutable" not in (cc or ""), ctx
            m = re.search(r"max-age=(\d+)", cc or "")
            assert not (m and int(m.group(1)) > 0), ctx
