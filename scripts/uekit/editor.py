import fcntl
import hashlib
import os
import secrets
import select
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

from uekit import mcp
from uekit import project as projects
from uekit import watchdog

DEADLINE_SECONDS = 1800
PORT_WAIT_SECONDS = 90
PROCESS_SECONDS = 60
INIT_LINE = "(Engine Initialization) Total time"
GUARD_SECONDS = 10
FORCE_GRACE_SECONDS = 30
KILL_WAIT_SECONDS = 10
GUARD_START_SECONDS = 30
GUARD_ANSWER_SECONDS = 5
GUARD_SCRIPT = Path(__file__).with_name("launchguard.py")


def _within(deadline, doing):
    if time.monotonic() >= deadline:
        sys.exit(f"editor not ready within {DEADLINE_SECONDS} s: {doing}")


def _lock(project, deadline):
    folder = Path.home() / ".cache" / "unreal-agent-kit"
    folder.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha1(str(project.uproject).encode()).hexdigest()[:12]
    handle = open(folder / f"editor-{key}.lock", "w")
    while True:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return handle
        except BlockingIOError:
            _within(deadline, "another `ue editor` call holds the lock")
            time.sleep(1)


def _port_free(port):
    with socket.socket() as probe:
        try:
            probe.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def _signal(pid, verified):
    if not verified(pid):
        return False
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        return False
    return True


def _require_agent(identity, project, expected_pid=None):
    if (expected_pid is not None and identity["pid"] != expected_pid) or not projects.is_agent_identity(identity, project):
        sys.exit(f"MCP port {project.mcp_port} is served by pid {identity['pid']} ({identity['project']}), "
                 f"not an agent-mode editor of {project.uproject}")
    return identity


def _identity_or_free_port(project, deadline):
    port_end = min(deadline, time.monotonic() + PORT_WAIT_SECONDS)
    while not _port_free(project.mcp_port):
        identity = mcp.editor_identity(project.mcp_port)
        if identity is not None:
            return identity
        if time.monotonic() >= port_end and not _port_free(project.mcp_port):
            sys.exit(f"MCP port {project.mcp_port} still in use, find the owner with: lsof -nP -iTCP:{project.mcp_port}")
        time.sleep(1)
    return None


def _launch(project, deadline, extra, marker, lock):
    _within(deadline, "before launch")
    log = projects.agent_log(project)
    launched_at = time.time()
    guard = _launch_guard(project, marker, lock, [
        "open", "-n", "-g", "-j", "-a", str(projects.editor_app(project)), "--args", str(project.uproject), "-AgentMode",
        marker, f"-abslog={log}", f"-ModelContextProtocolPort={project.mcp_port}",
        f"-ini:EditorPerProjectUserSettings:{projects.MCP_SECTION}:bAutoStartServer=True", *extra])
    process_end = time.monotonic() + PROCESS_SECONDS
    while not (pids := projects.launched_editors(project, marker)):
        if time.monotonic() >= process_end:
            sys.exit(f"no editor process appeared {PROCESS_SECONDS} s after launch, see {log}")
        time.sleep(1)
    started = _bound(project, pids[0], marker)
    if started is None:
        closed = _end(pids[0], _by_marker(pids[0], marker), 0, True)
        sys.exit(f"could not read the start time of the new editor pid {pids[0]}, "
                 + ("so it was closed" if closed else "and it is still running") + f", see {log}")
    return guard, pids[0], started, log, launched_at


def _wait_ready(project, pid, deadline, launch=None):
    while True:
        _within(deadline, f"no MCP answer on {project.mcp_port} from pid {pid}")
        identity = mcp.editor_identity(project.mcp_port)
        if identity is not None:
            return _require_agent(identity, project, pid)
        if not projects.is_editor_process(pid, project):
            sys.exit(f"the editor pid {pid} exited{f', see {launch[0]}' if launch else ''}")
        if launch is None:
            time.sleep(2)
            continue
        log, launched_at = launch
        if log.exists() and log.stat().st_mtime >= launched_at - 1:
            text = log.read_text(errors="replace")
            if INIT_LINE in text and f"Starting MCP server on port {project.mcp_port}" not in text:
                closed = _signal(pid, lambda target: projects.is_editor_process(target, project))
                sys.exit(f"the editor started without its MCP server on {project.mcp_port}"
                         f"{f', closed pid {pid}' if closed else ''}, see {log}")
        time.sleep(2)


def _watchdog_folder(project):
    return project.folder / "Saved" / "Agent"


def _exists(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _usage(pid):
    try:
        return watchdog.usage(pid)
    except OSError:
        return None


def _bound(project, pid, marker=None):
    end = time.monotonic() + GUARD_SECONDS
    while True:
        try:
            first = watchdog.usage(pid)
            break
        except OSError:
            if time.monotonic() >= end:
                return None
            time.sleep(0.5)
    if first is None or pid not in projects.launched_editors(project, marker):
        return None
    return first[1]


def _bound_identity(project, pid, wait=False):
    first = _usage(pid)
    again = mcp.editor_identity(project.mcp_port, wait=wait)
    if first is None or again is None or again["pid"] != pid or not projects.is_agent_identity(again, project):
        return None
    return first[1]


def _guard(project, pid, started, limit):
    folder = _watchdog_folder(project)
    try:
        current = watchdog.watched_limit(folder, pid, started)
        if current is None:
            folder.mkdir(parents=True, exist_ok=True)
            subprocess.Popen([sys.executable, watchdog.__file__, str(pid), str(started), str(limit), str(folder)],
                             start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
            end = time.monotonic() + GUARD_SECONDS
            while current is None and time.monotonic() < end:
                time.sleep(0.2)
                current = watchdog.watched_limit(folder, pid, started)
    except OSError:
        return None
    return current


def _require_guard(project, pid, started, limit, launched):
    current = _guard(project, pid, started, limit)
    if current == limit:
        return
    if current is not None:
        sys.exit(f"pid {pid} is already watched with a {current / watchdog.GIB:.1f} GB limit; "
                 "stop the editor to use another UE_EDITOR_MEMORY_GB")
    if not launched:
        sys.exit(f"could not attach the memory watchdog to pid {pid}")
    if _end(pid, _by_start(pid, started), 0, True):
        sys.exit(f"could not attach the memory watchdog to pid {pid}, so it was closed")
    sys.exit(f"could not attach the memory watchdog to pid {pid}, and it is still running")


def _hide(pid):
    script = f'tell application "System Events" to set visible of (first process whose unix id is {pid}) to false'
    result = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
    if result.returncode != 0:
        print(f"warning: could not hide pid {pid}: {result.stderr.strip()}", file=sys.stderr)


def _answer(answers, seconds):
    return os.read(answers, 1) if select.select([answers], [], [], seconds)[0] else None


def _launch_guard(project, marker, lock, command):
    reader, writer = os.pipe()
    answers, answer_writer = os.pipe()
    try:
        subprocess.Popen([sys.executable, str(GUARD_SCRIPT), marker, os.path.realpath(projects.editor_binary(project)),
                          str(_watchdog_folder(project) / "launch-guard.log"), str(lock.fileno()), *command],
                         stdin=reader, stdout=answer_writer, stderr=subprocess.DEVNULL, start_new_session=True,
                         pass_fds=(lock.fileno(),))
    except OSError as error:
        os.close(writer)
        os.close(answers)
        sys.exit(f"could not start the launch guard, no editor was launched: {error}")
    finally:
        os.close(reader)
        os.close(answer_writer)
    status = _answer(answers, GUARD_START_SECONDS)
    if status == b"s":
        return writer, answers
    os.close(writer)
    os.close(answers)
    if status is None:
        sys.exit(f"the launch guard did not start open within {GUARD_START_SECONDS} s; it closes any editor that launch starts")
    sys.exit(f"the launch guard {GUARD_SCRIPT} could not start open, no editor was launched")


def _tell(guard, message, answer):
    try:
        os.write(guard[0], message)
    except BrokenPipeError:
        return False
    return _answer(guard[1], GUARD_ANSWER_SECONDS) == answer


def _hand_over(guard):
    taken = _tell(guard, b"1", b"H")
    os.close(guard[0])
    os.close(guard[1])
    return taken


def marked_editors(binary, marker):
    listing = subprocess.run(["ps", "-ax", "-ww", "-o", "pid=,command="], capture_output=True, text=True).stdout
    rows = (line.strip().partition(" ") for line in listing.splitlines())
    return [int(pid) for pid, _, command in rows if pid.isdigit() and command.strip().startswith(f"{binary} ") and marker in command]


def close_launch(binary, marker, opening=lambda: False):
    end = None
    while not (pids := marked_editors(binary, marker)):
        if not opening():
            end = end or time.monotonic() + PROCESS_SECONDS
            if time.monotonic() >= end:
                return [], []
        time.sleep(1)
    return pids, [pid for pid in pids if not _end(pid, _by_marker(pid, marker), 0, True)]


def start(project, extra=(), new=False):
    try:
        limit = watchdog.limit_bytes()
    except ValueError as error:
        sys.exit(str(error))
    deadline = time.monotonic() + DEADLINE_SECONDS
    guard = None
    with _lock(project, deadline) as lock:
        identity = mcp.editor_identity(project.mcp_port)
        started = None
        if new and identity is not None:
            sys.exit(f"a {project.name} editor already answers on MCP (pid {identity['pid']}), --new does not reuse it")
        if identity is None:
            pending = projects.launched_editors(project)
            if new and pending:
                sys.exit(f"{project.name} editors launched by ue are still starting (pids {pending}), --new does not reuse them")
            if pending:
                started = _bound(project, pending[0])
                if started is None:
                    sys.exit(f"the editor pid {pending[0]} exited or its start time could not be read")
                _require_guard(project, pending[0], started, limit, launched=False)
                identity = _wait_ready(project, pending[0], deadline)
            else:
                identity = _identity_or_free_port(project, deadline)
                if new and identity is not None:
                    sys.exit(f"a {project.name} editor came up on MCP (pid {identity['pid']}), --new does not reuse it")
                if identity is None:
                    marker = f"{projects.launch_marker(project)}{secrets.token_hex(4)}"
                    guard, pid, started, log, launched_at = _launch(project, deadline, extra, marker, lock)
                    _require_guard(project, pid, started, limit, launched=True)
                    if not (_tell(guard, b"w", b"W") if new else _hand_over(guard)):
                        sys.exit(f"the launch guard did not take the editor pid {pid}, it closes it")
                    guard = guard if new else None
                    identity = _wait_ready(project, pid, deadline, (log, launched_at))
        identity = _require_agent(identity, project)
        if started is None:
            started = _bound_identity(project, identity["pid"])
            if started is None:
                sys.exit(f"could not confirm the editor pid {identity['pid']} again")
        _require_guard(project, identity["pid"], started, limit, launched=False)
        _hide(identity["pid"])
        _within(deadline, "hiding the editor")
        print(f"{project.name} editor ready (pid {identity['pid']}, start {started}, MCP {project.mcp_url}), "
              f"stopped above {limit / watchdog.GIB:.0f} GB of memory (UE_EDITOR_MEMORY_GB, log "
              f"{_watchdog_folder(project) / 'memory-watchdog.log'})", flush=True)
        if guard is not None and not _hand_over(guard):
            sys.exit(f"the launch guard did not take the editor pid {identity['pid']}, it closes it")
    return 0


def _by_start(pid, started):
    return lambda: watchdog.instance_state(pid, started)


def _by_marker(pid, marker):
    def state():
        if not _exists(pid):
            return "other"
        listing = subprocess.run(["ps", "-ww", "-o", "command=", "-p", str(pid)], capture_output=True, text=True)
        if listing.returncode != 0 or not listing.stdout.strip():
            return "unknown"
        return "same" if marker in listing.stdout else "other"
    return state


def _gone(state, seconds):
    end = time.monotonic() + seconds
    while state() != "other":
        if time.monotonic() >= end:
            return False
        time.sleep(1)
    return True


def _end(pid, state, grace, force):
    for number, seconds in ((signal.SIGTERM, grace), (signal.SIGKILL, KILL_WAIT_SECONDS)):
        if number == signal.SIGKILL and not force:
            return False
        if state() == "same":
            try:
                os.kill(pid, number)
            except ProcessLookupError:
                pass
        if _gone(state, seconds):
            return True
    return False


def _stop_instance(project, instance, force):
    try:
        pid, started = (int(part) for part in instance.split(":"))
    except ValueError:
        sys.exit(f"--instance takes <pid>:<start> as printed by ue editor, got {instance!r}")
    if watchdog.instance_state(pid, started) == "other":
        print(f"{project.name} editor pid {pid} (start {started}) is not running")
        return 0
    if pid not in projects.launched_editors(project):
        sys.exit(f"pid {pid} is not a {project.name} editor that ue launched, so it was not stopped")
    if not _end(pid, _by_start(pid, started), 120, force):
        sys.exit(f"pid {pid} still running 120 s after SIGTERM" + (" and after SIGKILL" if force else ""))
    print(f"{project.name} editor stopped (pid {pid})")
    return 0


def stop(project, force=False, instance=None):
    if instance is not None:
        return _stop_instance(project, instance, force)
    try:
        identity = mcp.editor_identity(project.mcp_port, wait=True)
    except mcp.EditorBusy:
        sys.exit(f"the {project.name} editor stayed busy with a slow task, so it was not stopped")
    if identity is None or not projects.is_agent_identity(identity, project):
        candidates = projects.launched_editors(project)
        if not candidates:
            print(f"no agent-mode {project.name} editor is running")
            return 0
        if not force:
            sys.exit(f"no agent-mode {project.name} editor answers on MCP {project.mcp_port}; processes launched by ue: "
                     f"{candidates} (check them, then `ue stop --force` terminates them)")
        found = {}
        left = []
        for pid in candidates:
            try:
                first = watchdog.usage(pid)
            except OSError:
                left.append(pid)
                continue
            if first is not None:
                found[pid] = first[1]
        confirmed = set(projects.launched_editors(project))
        for pid, started in found.items():
            if pid not in confirmed:
                if watchdog.instance_state(pid, started) != "other":
                    left.append(pid)
            elif not _end(pid, _by_start(pid, started), FORCE_GRACE_SECONDS, True):
                left.append(pid)
        if left:
            sys.exit(f"{project.name} editor processes {left} are still running or could not be confirmed as ue-launched")
        print(f"{project.name} editor terminated (pids {candidates})")
        return 0
    pid = identity["pid"]
    if projects.launch_marker(project) not in identity["command_line"]:
        sys.exit(f"pid {pid} is an agent-mode {project.name} editor that ue did not launch, so it was not stopped")
    try:
        started = _bound_identity(project, pid, wait=True)
    except mcp.EditorBusy:
        sys.exit(f"the {project.name} editor stayed busy with a slow task, so it was not stopped")
    if started is None:
        if not _exists(pid):
            print(f"{project.name} editor stopped (pid {pid})")
            return 0
        sys.exit(f"pid {pid} answered as the editor but could not be confirmed again, so it was not stopped")
    if not _end(pid, _by_start(pid, started), 120, force):
        sys.exit(f"pid {pid} still running 120 s after SIGTERM" + (" and after SIGKILL" if force else ""))
    print(f"{project.name} editor stopped (pid {pid})")
    return 0
