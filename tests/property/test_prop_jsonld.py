"""Property-based regression tests for the site's JSON-LD (scripts/build_pages.py, src/pages/*.jsonld, public/) (LO-10).

The corpus tests read the repo's files at runtime; no values from them are hardcoded here.
page_ld is called with page_lastmod patched (it shells out to git) and SRC pointed at a temp dir for the fuzz test.
"""
import importlib
import json
import re
import sys
import tempfile
from pathlib import Path

import pytest
from hypothesis import given, settings, strategies as st

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
PUBLIC = ROOT / "public"
SRC_PAGES = ROOT / "src" / "pages"
FAKE_DATE = "2000-01-02"


def _load_build_pages():
    """Import scripts/build_pages.py; main() is guarded by __name__, so import only reads pages.json."""
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    return importlib.import_module("build_pages")


bp = _load_build_pages()

LD_RE = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.S)
BUILT_PAGES = sorted(PUBLIC.glob("**/index.html"))
SRC_LD_FILES = sorted(SRC_PAGES.glob("*.jsonld"))
CFG_PAGES = [p for p in bp.CFG["pages"]]


def ld_blocks_of_html(path):
    return [json.loads(raw) for raw in LD_RE.findall(path.read_text(encoding="utf-8"))]


def walk(x):
    """Every dict in a nested JSON structure, depth first, parents before children (the order qa.py uses)."""
    if isinstance(x, dict):
        yield x
        for v in x.values():
            yield from walk(v)
    elif isinstance(x, list):
        for v in x:
            yield from walk(v)


def org_nodes(x):
    return [n for n in walk(x) if str(n.get("@id", "")).endswith("#org") and len(n) > 1]


def home_org():
    """The canonical Organization node: the first full #org node on the built home page (what qa.py compares to)."""
    for blk in ld_blocks_of_html(PUBLIC / "index.html"):
        nodes = org_nodes(blk)
        if nodes:
            return nodes[0]
    raise AssertionError("public/index.html has no full #org node")


def types_of(n):
    t = n.get("@type")
    return t if isinstance(t, list) else [t]


def org_mismatches(blocks, canonical):
    return [n for blk in blocks for n in org_nodes(blk) if n != canonical]


def bare_price_problems(blocks):
    """Offer nodes whose priceSpecification states an exact price, lacks minPrice, or has maxPrice < minPrice."""
    bad = []
    for blk in blocks:
        for n in walk(blk):
            if "Offer" not in types_of(n):
                continue
            if "price" in n:
                bad.append(("offer price", n.get("name")))
            specs = n.get("priceSpecification")
            if specs is None:
                continue
            for spec in specs if isinstance(specs, list) else [specs]:
                if not isinstance(spec, dict):
                    bad.append(("non-object priceSpecification", n.get("name")))
                    continue
                if "price" in spec:
                    bad.append(("bare price", n.get("name")))
                if "minPrice" not in spec:
                    bad.append(("no minPrice", n.get("name")))
                elif "maxPrice" in spec and not float(spec["maxPrice"]) >= float(spec["minPrice"]):
                    bad.append(("maxPrice < minPrice", n.get("name")))
    return bad


# --- 47714e6: one Organization node -------------------------------------------------------------------------------

@settings(max_examples=100, deadline=None)
@given(page=st.sampled_from(BUILT_PAGES + [PUBLIC / "schema.jsonld"]))
def test_built_pages_org_nodes_equal_home(page):
    """47714e6: for all built pages, every JSON-LD node whose @id is the #org id and says more than its @id is
    deeply equal to the home page's Organization node."""
    canonical = home_org()
    blocks = [json.loads(page.read_text(encoding="utf-8"))] if page.suffix == ".jsonld" else ld_blocks_of_html(page)
    assert org_mismatches(blocks, canonical) == []


@settings(max_examples=100, deadline=None)
@given(p=st.sampled_from(CFG_PAGES))
def test_page_ld_org_nodes_equal_home(p):
    """47714e6: for all pages in pages.json, the graph page_ld builds (src/pages/<id>.jsonld included) carries no
    #org node with more than an @id unless it is deeply equal to the home page's Organization node."""
    canonical = home_org()
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(bp, "page_lastmod", lambda _p: FAKE_DATE)
        ld = bp.page_ld(p)
    assert org_mismatches([ld], canonical) == []


_scalar = st.one_of(st.none(), st.booleans(), st.integers(), st.floats(allow_nan=False), st.text(max_size=12),
                    st.just("@AREA"))
_json = st.recursive(_scalar, lambda kids: st.one_of(st.lists(kids, max_size=3),
                                                     st.dictionaries(st.text(max_size=6), kids, max_size=3)),
                     max_leaves=8)
_node = st.one_of(
    st.fixed_dictionaries({"@type": st.sampled_from(["Article", "Service", "Thing", "WebPage"])},
                          optional={"name": st.sampled_from(["Vendor A", "ACME-TEST"]), "x": _json}),
    st.dictionaries(st.text(max_size=6), _json, max_size=3),
)
_graph_item = st.one_of(_node, st.text(max_size=12), st.integers(), st.none(), st.booleans(), st.lists(_json, max_size=3))


@settings(max_examples=100, deadline=None)
@given(extra=st.lists(_graph_item, max_size=8))
def test_page_ld_tolerates_non_dict_graph_items(extra):
    """47714e6: page_ld must not raise for any src jsonld graph mixing dicts with non-dict items (strings, ints, None,
    lists), and every Article dict still gets the page's build-stamped dateModified."""
    p = {"id": "acme-test", "type": "WebPage", "path": "/acme-test/", "title": "ACME-TEST page",
         "description": "Vendor A test page.", "crumb": "ACME-TEST"}
    with tempfile.TemporaryDirectory() as d, pytest.MonkeyPatch.context() as mp:
        Path(d, "acme-test.jsonld").write_text(json.dumps(extra), encoding="utf-8")
        mp.setattr(bp, "SRC", Path(d))
        mp.setattr(bp, "page_lastmod", lambda _p: FAKE_DATE)
        ld = bp.page_ld(p)
    graph = ld["@graph"]
    assert len(graph) == 2 + len(extra)
    for g in graph[2:]:
        if isinstance(g, dict) and g.get("@type") == "Article":
            assert g["dateModified"] == FAKE_DATE


# --- 3ef977c: starting prices are minPrice, never a bare price ----------------------------------------------------

@settings(max_examples=100, deadline=None)
@given(f=st.sampled_from(SRC_LD_FILES))
def test_src_jsonld_offers_use_min_price(f):
    """3ef977c: for all Offer nodes in src/pages/*.jsonld, priceSpecification uses minPrice (maxPrice >= minPrice when
    present) and never a bare price."""
    assert bare_price_problems([json.loads(f.read_text(encoding="utf-8"))]) == []


@settings(max_examples=100, deadline=None)
@given(page=st.sampled_from(BUILT_PAGES + [PUBLIC / "schema.jsonld"]))
def test_built_jsonld_offers_use_min_price(page):
    """3ef977c: for all Offer nodes in the built pages' JSON-LD (and public/schema.jsonld), walked recursively,
    priceSpecification uses minPrice (maxPrice >= minPrice when present) and never a bare price."""
    blocks = [json.loads(page.read_text(encoding="utf-8"))] if page.suffix == ".jsonld" else ld_blocks_of_html(page)
    assert bare_price_problems(blocks) == []


@settings(max_examples=100, deadline=None)
@given(price=st.integers(min_value=0, max_value=10**6), nest=st.integers(min_value=0, max_value=3))
def test_price_checker_flags_bare_price(price, nest):
    """3ef977c: the checker used above flags any Offer whose priceSpecification carries a bare price, at any depth
    (guards the corpus tests against passing vacuously)."""
    node = {"@type": "Offer", "name": "Vendor A",
            "priceSpecification": {"@type": "UnitPriceSpecification", "price": price, "priceCurrency": "USD"}}
    for _ in range(nest):
        node = {"@graph": [{"@type": "OfferCatalog", "itemListElement": [node]}]}
    assert ("bare price", "Vendor A") in bare_price_problems([node])


def test_build_is_not_the_monthly_offer():
    """An answer engine must not quote the monthly retainer as the build price."""
    def service(slug):
        nodes = walk(ld_blocks_of_html(PUBLIC / slug / "index.html"))
        return next(n for n in nodes if n.get("@type") == "Service" and n.get("@id") == bp.SITE + f"/{slug}/#service")

    build = service("ai-implementation")
    managed = service("managed-ai")
    assert build["isRelatedTo"]["@id"] == managed["@id"]
    assert bp.PRICE_BUILD_LINE in build["description"]
    assert not any(node.get("unitCode") == "MON" for node in walk(build))
    assert managed["offers"]["priceSpecification"]["unitCode"] == "MON"
    assert bp.PRICE_BUILD_LINE in managed["offers"]["description"]


def test_day_offers_include_region_and_conditions():
    for slug in ("pricing", "ai-consulting"):
        nodes = walk(ld_blocks_of_html(PUBLIC / slug / "index.html"))
        days = [n for n in nodes if n.get("@type") == "Offer" and n.get("name") in ("On-site day", "On-site work")]
        assert days
        for offer in days:
            assert offer["eligibleRegion"]["name"] == "Greater St. Louis"
            assert bp.PRICE_ONSITE in offer["description"]


def test_review_terms_have_one_visible_target_per_page():
    """Structured offers can repeat the terms. Readers should see one full paragraph."""
    for route in ["/", "/privacy/"] + [p["path"] for p in CFG_PAGES]:
        path = PUBLIC / route.strip("/") / "index.html"
        doc = path.read_text(encoding="utf-8")
        body = doc.split("<main", 1)[1].split("</main>", 1)[0]
        md = path.with_suffix(".md").read_text(encoding="utf-8")
        count = body.count(bp.PRICE_ONSITE)
        assert count <= 1, path
        assert md.count(bp.PRICE_ONSITE) == count, path
        if 'href="#on-site-review"' in body:
            assert count == 1 and body.count('id="on-site-review"') == 1, path
            url = re.search(r'<link rel="canonical" href="([^"]+)"', doc)[1]
            assert f"]({url}#on-site-review)" in md, path
    assert (PUBLIC / "llms.txt").read_text(encoding="utf-8").count(bp.PRICE_ONSITE) == 1


def test_managed_ai_answer_explains_support_across_formats():
    path = PUBLIC / "managed-ai" / "index.html"
    question = "What does lumic do for you once an AI agent goes live?"
    answer = next(n["acceptedAnswer"]["text"] for n in walk(ld_blocks_of_html(path))
                  if n.get("@type") == "Question" and n.get("name") == question)
    opening = answer.split(". ", 1)[0]
    assert all(word in opening for word in ("lumic checks", "daily", "fixes", "report", "month"))
    for file in (path, path.with_suffix(".md"), PUBLIC / "llms-full.txt", PUBLIC / "schema.jsonld"):
        assert answer in file.read_text(encoding="utf-8"), file
