"""Nothing this script starts may outlive it (2026-12-25).

A stopped qa.py run left its Chrome tree behind: about 500 processes and 16 GB. On Windows a child does not end with
its parent, so tie_children() puts this process in a Job Object that Windows ends as a whole when the process goes
away, however it goes away (crash, taskkill, a time limit). Everything it starts after that joins the job.
deadline() ends a run that nobody is waiting for any more. Off Windows tie_children() does nothing.
"""
import os
import sys
import threading

_job = None  # the open handle is what keeps the job alive: never close it


def tie_children():
    """True when the kill-on-close job is in place."""
    global _job
    if sys.platform != "win32" or _job:
        return bool(_job)
    import ctypes
    from ctypes import wintypes as w

    class Basic(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", w.LARGE_INTEGER), ("PerJobUserTimeLimit", w.LARGE_INTEGER),
                    ("LimitFlags", w.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t), ("MaximumWorkingSetSize", ctypes.c_size_t),
                    ("ActiveProcessLimit", w.DWORD), ("Affinity", ctypes.c_size_t), ("PriorityClass", w.DWORD), ("SchedulingClass", w.DWORD)]

    class Extended(ctypes.Structure):
        _fields_ = [("Basic", Basic), ("IoInfo", ctypes.c_ulonglong * 6), ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateJobObjectW.restype = w.HANDLE
    k.CreateJobObjectW.argtypes = [w.LPVOID, w.LPCWSTR]
    k.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, w.LPVOID, w.DWORD]
    k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
    k.GetCurrentProcess.restype = w.HANDLE
    k.CloseHandle.argtypes = [w.HANDLE]
    job = k.CreateJobObjectW(None, None)
    info = Extended()
    info.Basic.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if job and k.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)) \
            and k.AssignProcessToJobObject(job, k.GetCurrentProcess()):
        _job = job
        return True
    print(f"note: child processes are not tied to this run (Windows error {ctypes.get_last_error()})", file=sys.stderr)
    if job:
        k.CloseHandle(job)
    return False


def deadline(seconds):
    """Fail and end the process (and with tie_children, all it started) after `seconds`."""
    def say():
        print(f"stopped: still running after {seconds} s", flush=True)

    def end():
        t = threading.Thread(target=say, daemon=True)  # a print to a full or closed pipe must not stop the exit
        t.start()
        t.join(2)
        os._exit(1)
    t = threading.Timer(seconds, end)
    t.daemon = True
    t.start()
    return t
