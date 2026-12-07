"""Property-based regression tests for wrangler.jsonc assets.directory (LO-10).

07906c8 moved the served site into public/ because "directory": "./" made
wrangler upload the whole repo root (/.git/HEAD and .wrangler were fetchable).
"""
import itertools
import json
import os
from pathlib import Path

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "wrangler.jsonc"

FORBIDDEN_SEGMENTS = {".git", ".wrangler", "node_modules"}
FORBIDDEN_NAMES = {"wrangler.json", "wrangler.jsonc", "wrangler.toml", ".env", ".dev.vars"}


def strip_jsonc(text):
    """Remove // and /* */ comments outside string literals, then trailing commas."""
    out, i, n = [], 0, len(text)
    in_str = False
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if c == '"':
                in_str = False
            i += 1
        elif c == '"':
            in_str = True
            out.append(c)
            i += 1
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
        else:
            out.append(c)
            i += 1
    s = "".join(out)
    # Drop trailing commas before } or ] (outside strings: re-scan safely).
    res, in_str, k = [], False, 0
    while k < len(s):
        c = s[k]
        if in_str:
            res.append(c)
            if c == "\\" and k + 1 < len(s):
                res.append(s[k + 1])
                k += 2
                continue
            if c == '"':
                in_str = False
        elif c == '"':
            in_str = True
            res.append(c)
        elif c == ",":
            m = k + 1
            while m < len(s) and s[m] in " \t\r\n":
                m += 1
            if m < len(s) and s[m] in "}]":
                k += 1
                continue
            res.append(c)
        else:
            res.append(c)
        k += 1
    return "".join(res)


def load_config(path):
    return json.loads(strip_jsonc(Path(path).read_text(encoding="utf-8")))


def assets_violations(repo_root, config):
    """Return a list of reasons the assets config would publish non-public repo files."""
    repo_root = Path(repo_root).resolve()
    directory = (config.get("assets") or {}).get("directory")
    if not directory:
        return ["assets.directory missing"]
    assets = (repo_root / directory).resolve()
    problems = []
    if assets == repo_root:
        problems.append(f"assets.directory {directory!r} is the repo root")
    if (repo_root / ".git") == assets or assets in (repo_root / ".git").parents:
        problems.append(f"assets.directory {directory!r} contains .git")
    if not assets.is_dir():
        problems.append(f"assets.directory {directory!r} does not exist")
        return problems
    main = config.get("main")
    main_path = (repo_root / main).resolve() if main else None
    for rel in walk_assets(assets):
        problems.extend(path_violations(rel, assets, main_path))
    return problems


def walk_assets(assets):
    rels = []
    for dirpath, dirnames, filenames in os.walk(assets):
        for d in dirnames:
            rels.append(Path(dirpath, d).relative_to(assets))
        for f in filenames:
            rels.append(Path(dirpath, f).relative_to(assets))
    return sorted(rels)


def path_violations(rel, assets, main_path=None):
    rel = Path(rel)
    problems = []
    bad = FORBIDDEN_SEGMENTS.intersection(rel.parts)
    if bad:
        problems.append(f"{rel} is under {sorted(bad)}")
    if rel.name in FORBIDDEN_NAMES:
        problems.append(f"{rel} is a config/secret file")
    if rel.as_posix().endswith("src/worker.js"):
        problems.append(f"{rel} is worker source")
    if main_path is not None and (assets / rel).resolve() == main_path:
        problems.append(f"{rel} is the worker entrypoint")
    return problems


REAL_CONFIG = load_config(CONFIG)
REAL_ASSETS = (ROOT / REAL_CONFIG["assets"]["directory"]).resolve()
REAL_FILES = walk_assets(REAL_ASSETS) if REAL_ASSETS.is_dir() else []


def test_real_wrangler_assets_directory_is_public_only():
    """07906c8: the real wrangler.jsonc assets.directory is not the repo root,
    not an ancestor of .git, and no deployed asset path is under .git/,
    .wrangler/, node_modules, nor is a wrangler config, .env, or src/worker.js."""
    assert REAL_ASSETS != ROOT.resolve()
    assert REAL_FILES, "assets directory is empty or missing"
    assert assets_violations(ROOT, REAL_CONFIG) == []


@settings(max_examples=100, deadline=None)
@given(rel=st.sampled_from(REAL_FILES or [Path("index.html")]))
def test_every_real_deployed_path_is_public(rel):
    """07906c8: for every path in the real deployed assets dir, no segment is in
    {.git, .wrangler, node_modules} and it is not a wrangler config, .env or worker source."""
    assert path_violations(rel, REAL_ASSETS, (ROOT / REAL_CONFIG["main"]).resolve()) == []
    assert (ROOT / ".git").resolve() not in (REAL_ASSETS / rel).resolve().parents


# Synthetic repo layouts: show the checker rejects the pre-fix "./" config.
_counter = itertools.count()
BUGGY_DIRS = ["./", ".", "public/..", "./public/../"]
segment = st.text(alphabet="abcdefghijklmnopqrstuvwxyz0123456789-_", min_size=1, max_size=8)


def _build_repo(root, public_files):
    (root / ".git").mkdir(parents=True)
    (root / ".git" / "HEAD").write_text("ref: refs/heads/main\n")
    (root / ".wrangler" / "state").mkdir(parents=True)
    (root / ".wrangler" / "state" / "cache.bin").write_text("x")
    (root / "src").mkdir()
    (root / "src" / "worker.js").write_text("export default {}")
    (root / "public").mkdir()
    for parts in public_files:
        p = root.joinpath("public", *parts)
        if p.is_dir() or any(q.is_file() for q in p.parents):
            continue  # file/dir name collision between generated paths
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("<p>ok</p>")


def _write_config(root, directory, comment_url):
    text = (
        "{\n"
        f'  // see {comment_url} for docs\n'
        '  "name": "decoy", "homepage": "' + comment_url + '",\n'
        '  "main": "src/worker.js",\n'
        '  "assets": { "directory": ' + json.dumps(directory) + ', }, /* trailing */\n'
        "}\n"
    )
    (root / "wrangler.jsonc").write_text(text)
    return text


@settings(max_examples=60, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
@given(
    public_files=st.lists(st.lists(segment, min_size=1, max_size=3), min_size=1, max_size=5),
    buggy=st.sampled_from(BUGGY_DIRS),
    good=st.sampled_from(["./public", "public", "public/", "./public/"]),
    host=segment,
)
def test_checker_rejects_repo_root_assets_dir(tmp_path, public_files, buggy, good, host):
    """07906c8: for synthetic repos, the checker accepts assets.directory './public'
    and rejects the buggy repo-root config ('./' and equivalents), which would
    publish .git/HEAD, .wrangler/ and wrangler.jsonc."""
    root = tmp_path / f"repo-{next(_counter)}"
    url = f"https://{host}.example.com//path"
    _build_repo(root, public_files)

    _write_config(root, good, url)
    cfg = load_config(root / "wrangler.jsonc")
    assert cfg["homepage"] == url  # '//' inside a string must survive comment stripping
    assert assets_violations(root, cfg) == []

    _write_config(root, buggy, url)
    cfg = load_config(root / "wrangler.jsonc")
    problems = assets_violations(root, cfg)
    joined = "\n".join(problems)
    assert "repo root" in joined
    assert ".git" in joined and ".wrangler" in joined and "wrangler.jsonc" in joined
