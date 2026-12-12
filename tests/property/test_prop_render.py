"""Property-based regression tests for video/demos/render.py (LO-10).

render.py parses sys.argv at import time and main() drives Playwright and
ffmpeg. We exercise it unchanged: load the module fresh with a synthetic
sys.argv, inject a fake ``playwright.sync_api`` that records every
``window.seek(t)`` call, point tempfile.gettempdir at a scratch dir, and
stub subprocess.run so ffmpeg can never be launched.
"""
import importlib.util
import itertools
import subprocess
import sys
import tempfile
import types
from pathlib import Path

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parents[2]
RENDER = ROOT / "video" / "demos" / "render.py"
DEMOS = sorted(p.parent.name for p in (ROOT / "video" / "demos").glob("*/demo.html"))
_counter = itertools.count()


class _FakePage:
    def __init__(self, log):
        self.log = log

    def goto(self, url, wait_until=None):
        self.log["goto"].append(url)

    def evaluate(self, expr):
        if expr.startswith("window.seek(") and expr.endswith(")"):
            self.log["seeks"].append(float(expr[len("window.seek("):-1]))
            return None
        if "DURATION" in expr:
            return [1.0, 0.5]
        return True

    def screenshot(self, path):
        Path(path).write_bytes(b"\x89PNG fake")
        self.log["shots"].append(path)


class _FakeBrowser:
    def __init__(self, log):
        self.log = log

    def new_page(self, **kw):
        return _FakePage(self.log)

    def close(self):
        pass


class _FakePW:
    def __init__(self, log):
        self.chromium = types.SimpleNamespace(launch=lambda **kw: _FakeBrowser(log))

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _run_render(argv, scratch, mp):
    """Import render.py fresh under ``argv`` and run main(); return (module, log)."""
    log = {"seeks": [], "shots": [], "goto": [], "subprocess": []}
    sync_api = types.ModuleType("playwright.sync_api")
    sync_api.sync_playwright = lambda: _FakePW(log)
    pkg = types.ModuleType("playwright")
    pkg.sync_api = sync_api
    mp.setitem(sys.modules, "playwright", pkg)
    mp.setitem(sys.modules, "playwright.sync_api", sync_api)
    mp.setattr(tempfile, "gettempdir", lambda: str(scratch / "tmp"))
    mp.setattr(subprocess, "run", lambda *a, **k: log["subprocess"].append(a))
    mp.setattr(sys, "argv", ["render.py", *argv])
    mp.setattr(sys, "dont_write_bytecode", True)  # keep video/demos/ free of __pycache__
    (scratch / "tmp").mkdir(parents=True, exist_ok=True)
    spec = importlib.util.spec_from_file_location(f"_lo10_render_{next(_counter)}", RENDER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    log["parsed_out"] = mod.OUT
    if "--out" not in argv:
        # Default OUT is inside the repo (video/demos/out/<name>); redirect the writes to scratch.
        mod.OUT = scratch / "default-out"
    mod.main()
    return mod, log


# Non-negative times only: a leading "-" is rejected by render.py's own arg guard.
times_st = st.lists(
    st.one_of(
        st.integers(min_value=0, max_value=600),
        st.floats(min_value=0, max_value=600, allow_nan=False, allow_infinity=False),
    ),
    min_size=1,
    max_size=8,
)
segment_st = st.text(alphabet="abcdefghijklmnopqrstuvwxyz0123456789_.", min_size=1, max_size=10).filter(
    lambda s: s not in {".", ".."}
)


@pytest.mark.skipif(not DEMOS, reason="no video/demos/*/demo.html present")
@settings(max_examples=100, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
@given(
    name=st.sampled_from(DEMOS or ["none"]),
    times=times_st,
    out_parts=st.lists(segment_st, min_size=1, max_size=3),
    out_first=st.booleans(),
    with_out=st.booleans(),
)
def test_at_list_does_not_swallow_other_flags(tmp_path, name, times, out_parts, out_first, with_out):
    """29c5fa4: for argv '<name> --at t1..tn' combined (in either order) with
    '--out <path>', the frame times main() seeks to equal exactly [t1..tn] and
    the --out value is used untouched as the output directory."""
    scratch = tmp_path / f"ex{next(_counter)}"
    out = scratch.joinpath("out", *out_parts)
    # Match the parser's timing. On Windows, resolving "0." after mkdir
    # returns "0" even though resolve() kept the dot before it existed.
    expected_out = out.resolve()
    at_args = ["--at", *map(str, times)]
    out_args = ["--out", str(out)] if with_out else []
    argv = [name, *(out_args + at_args if out_first else at_args + out_args)]

    with pytest.MonkeyPatch.context() as mp:
        mod, log = _run_render(argv, scratch, mp)

    assert log["seeks"] == [float(t) for t in times]
    assert log["subprocess"] == [], "ffmpeg must not be invoked in --at mode"
    if with_out:
        assert log["parsed_out"] == expected_out
        assert out.is_dir()
        for t in times:
            assert (out / f"t{float(t):05.2f}.png").exists()
    else:
        assert log["parsed_out"] == mod.HERE / "out" / name
