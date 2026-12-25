"""child_guard: when the script is killed or runs out of time, what it started goes too. Starts no browser."""
import subprocess
import sys
import time
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
PARENT = """
import subprocess, sys, time
sys.path.insert(0, sys.argv[1])
import child_guard
if sys.argv[2] == "tied":
    assert child_guard.tie_children()
if sys.argv[3] != "0":
    child_guard.deadline(float(sys.argv[3]))
grand = "import subprocess, sys, time; p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)']); print(p.pid, flush=True); time.sleep(60)"
c = subprocess.Popen([sys.executable, "-c", grand], stdout=subprocess.PIPE, text=True)
print(c.pid, c.stdout.readline().strip(), flush=True)
time.sleep(60)
"""
windows = pytest.mark.skipif(sys.platform != "win32", reason="Job Objects are a Windows feature")


def alive(pid):
    out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True).stdout
    return str(pid) in out


def gone(pids, seconds=20):
    end = time.time() + seconds
    while time.time() < end:
        if not any(alive(p) for p in pids):
            return True
        time.sleep(0.3)
    return False


def start(tied, limit="0"):
    p = subprocess.Popen([sys.executable, "-c", PARENT, str(SCRIPTS), tied, limit], stdout=subprocess.PIPE, text=True)
    return p, [int(x) for x in p.stdout.readline().split()]


@windows
def test_a_hard_kill_takes_the_child_and_grandchild():
    p, pids = start("tied")
    assert len(pids) == 2 and all(alive(x) for x in pids)
    p.kill()  # this process only, no /T
    assert gone(pids)


@windows
def test_without_the_guard_they_would_stay():
    p, pids = start("loose")
    try:
        p.kill()
        p.wait()
        time.sleep(1)
        assert all(alive(x) for x in pids)
    finally:
        for x in pids:
            subprocess.run(["taskkill", "/PID", str(x), "/T", "/F"], capture_output=True)


@windows
def test_the_deadline_ends_the_run_and_its_children():
    p, pids = start("tied", "2")
    assert p.wait(timeout=30) == 1
    assert "stopped: still running after 2.0 s" in p.stdout.read()
    assert gone(pids)


def test_the_deadline_fires_when_nobody_reads_the_output():
    code = ("import os, sys, threading, time; sys.path.insert(0, sys.argv[1]); import child_guard; child_guard.deadline(2)\n"
            "threading.Thread(target=lambda: os.write(1, b'x' * 10_000_000), daemon=True).start(); time.sleep(60)")
    p = subprocess.Popen([sys.executable, "-c", code, str(SCRIPTS)], stdout=subprocess.PIPE)
    try:
        assert p.wait(timeout=30) == 1  # the pipe is full and never read
    finally:
        p.kill()
        p.stdout.close()


def test_off_windows_it_does_nothing(monkeypatch):
    sys.path.insert(0, str(SCRIPTS))
    import child_guard
    monkeypatch.setattr(child_guard, "_job", None)
    monkeypatch.setattr(child_guard.sys, "platform", "linux")
    assert child_guard.tie_children() is False
