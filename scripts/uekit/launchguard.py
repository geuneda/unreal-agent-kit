import os
import select
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from uekit import editor

WATCH_SECONDS = 30
REAP_SECONDS = 10


def _send(message):
    try:
        os.write(1, message)
    except BrokenPipeError:
        pass


def main(marker, binary, log, lock, *command):
    try:
        opener = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        return
    _send(b"s")
    watched, seen = False, None
    while True:
        if select.select([0], [], [], 1)[0]:
            message = os.read(0, 1)
            if message == b"w":
                watched = True
                _send(b"W")
                continue
            if message == b"1":
                _send(b"H")
                os.close(int(lock))
                try:
                    opener.wait(timeout=REAP_SECONDS)
                except subprocess.TimeoutExpired:
                    opener.kill()
                return
            break
        if not watched:
            seen = seen or (time.monotonic() if editor.marked_editors(binary, marker) else None)
            if seen is not None and time.monotonic() - seen > WATCH_SECONDS:
                break
    os.close(0)
    os.close(1)
    if opener.poll() is None:
        opener.kill()
    found, left = editor.close_launch(binary, marker, lambda: opener.poll() is None)
    os.close(int(lock))
    if found:
        with open(log, "a", encoding="utf-8") as file:
            file.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} ue editor did not hand over or confirm the memory watchdog "
                       f"for pids {found}: " + (f"{left} still running\n" if left else "closed them\n"))


if __name__ == "__main__":
    main(*sys.argv[1:])
