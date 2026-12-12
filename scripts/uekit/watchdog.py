import ctypes
import errno
import fcntl
import functools
import json
import math
import os
import queue
import signal
import sys
import threading
import time
from pathlib import Path

LIBPROC = ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True)
RUSAGE_INFO_V2 = 2
FOOTPRINT = 9
START_TIME = 10
POLL_SECONDS = 2
GRACE_SECONDS = 30
LOCK_TRIES = 20
LOG_FLUSH_SECONDS = 5
HEARTBEAT_SECONDS = 10
STALE_SECONDS = 30
GIB = 2**30


def usage(pid):
    info = (ctypes.c_uint64 * 32)()
    if LIBPROC.proc_pid_rusage(pid, RUSAGE_INFO_V2, ctypes.byref(info)) != 0:
        code = ctypes.get_errno()
        if code == errno.ESRCH:
            return None
        raise OSError(code, os.strerror(code))
    return info[FOOTPRINT], info[START_TIME]


def instance_state(pid, started):
    try:
        current = usage(pid)
    except OSError:
        return "unknown"
    return "same" if current is not None and current[1] == started else "other"


def limit_bytes():
    configured = os.environ.get("UE_EDITOR_MEMORY_GB")
    if not configured:
        return os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") // 2
    try:
        gigabytes = float(configured)
    except ValueError:
        gigabytes = math.nan
    if not (math.isfinite(gigabytes) and gigabytes > 0):
        raise ValueError(f"UE_EDITOR_MEMORY_GB must be a positive number of gigabytes, not {configured!r}")
    return int(gigabytes * GIB)


def _lock_path(folder, pid):
    return Path(folder) / f"memory-watchdog-{pid}.lock"


def _status_path(folder, pid):
    return Path(folder) / f"memory-watchdog-{pid}.json"


def watched_limit(folder, pid, started):
    try:
        status = json.loads(_status_path(folder, pid).read_text(encoding="utf-8"))
        fresh = time.time() - status["sampled"] <= STALE_SECONDS
        with open(_lock_path(folder, pid)) as handle:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                held = True
            else:
                held = False
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if not (held and fresh) or status.get("pid") != pid or status.get("started") != started:
        return None
    return status.get("limit")


def _stop(pid, started):
    plan = [(signal.SIGTERM, GRACE_SECONDS), (signal.SIGKILL, 0)]
    sent = []
    due = time.monotonic()
    while (state := instance_state(pid, started)) != "other":
        if state == "same" and plan and time.monotonic() >= due:
            number, wait = plan[0]
            try:
                os.kill(pid, number)
            except OSError:
                pass
            else:
                plan, sent, due = plan[1:], [*sent, number.name], time.monotonic() + wait
        time.sleep(1)
    return " then ".join(sent) or "nothing, it had exited"


def _publish(status, pid, started, limit, sampled):
    temporary = status.with_suffix(".tmp")
    temporary.write_text(json.dumps({"pid": pid, "started": started, "limit": limit, "sampled": sampled}),
                         encoding="utf-8")
    os.replace(temporary, status)


def _append(log, text):
    with open(log, "a", encoding="utf-8") as file:
        file.write(text)


def _run_io(tasks):
    while (task := tasks.get()) is not None:
        try:
            task()
        except OSError:
            pass


def _acquire(handle):
    for _ in range(LOCK_TRIES):
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except BlockingIOError:
            time.sleep(0.05)
    return False


def watch(pid, started, limit, folder):
    lock, status, log = _lock_path(folder, pid), _status_path(folder, pid), Path(folder) / "memory-watchdog.log"
    with open(lock, "a") as handle:
        if not _acquire(handle):
            return
        tasks = queue.SimpleQueue()
        worker = threading.Thread(target=_run_io, args=(tasks,), daemon=True)
        worker.start()

        def note(text):
            tasks.put(functools.partial(_append, log, f"{time.strftime('%Y-%m-%d %H:%M:%S')} {text}\n"))

        try:
            if instance_state(pid, started) != "same":
                return
            _publish(status, pid, started, limit, time.time())
            note(f"watching pid {pid} (start {started}), limit {limit / GIB:.1f} GB")
            peak, beat = 0, time.monotonic() + HEARTBEAT_SECONDS
            while True:
                try:
                    current = usage(pid)
                except OSError:
                    time.sleep(POLL_SECONDS)
                    continue
                if current is None or current[1] != started:
                    break
                if time.monotonic() >= beat:
                    tasks.put(functools.partial(_publish, status, pid, started, limit, time.time()))
                    beat = time.monotonic() + HEARTBEAT_SECONDS
                peak = max(peak, current[0])
                if current[0] > limit:
                    note(f"pid {pid} uses {current[0] / GIB:.1f} GB, over the limit {limit / GIB:.1f} GB, stopping it")
                    note(f"pid {pid} stopped with {_stop(pid, started)}")
                    return
                time.sleep(POLL_SECONDS)
            note(f"pid {pid} exited, peak {peak / GIB:.1f} GB")
        finally:
            tasks.put(None)
            worker.join(LOG_FLUSH_SECONDS)
            status.unlink(missing_ok=True)
            lock.unlink(missing_ok=True)


if __name__ == "__main__":
    watch(int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), sys.argv[4])
