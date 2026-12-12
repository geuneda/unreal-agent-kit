import fcntl
import hashlib
import os
import secrets
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

from uekit import mcp
from uekit import project as projects

DEADLINE_SECONDS = 1800
PORT_WAIT_SECONDS = 90
PROCESS_SECONDS = 60
INIT_LINE = "(Engine Initialization) Total time"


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


def _launch(project, deadline):
    _within(deadline, "before launch")
    marker = f"{projects.launch_marker(project)}{secrets.token_hex(4)}"
    log = projects.agent_log(project)
    launched_at = time.time()
    subprocess.run(["open", "-n", "-g", "-j", "-a", str(projects.editor_app(project)), "--args", str(project.uproject),
                    "-AgentMode", marker, f"-abslog={log}", f"-ModelContextProtocolPort={project.mcp_port}",
                    f"-ini:EditorPerProjectUserSettings:{projects.MCP_SECTION}:bAutoStartServer=True"], check=True)
    process_end = time.monotonic() + PROCESS_SECONDS
    while not (pids := projects.launched_editors(project, marker)):
        if time.monotonic() >= process_end:
            sys.exit(f"no editor process appeared {PROCESS_SECONDS} s after launch, see {log}")
        time.sleep(1)
    return pids[0], log, launched_at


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


def _hide(pid):
    script = f'tell application "System Events" to set visible of (first process whose unix id is {pid}) to false'
    result = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
    if result.returncode != 0:
        print(f"warning: could not hide pid {pid}: {result.stderr.strip()}", file=sys.stderr)


def start(project):
    deadline = time.monotonic() + DEADLINE_SECONDS
    with _lock(project, deadline):
        identity = mcp.editor_identity(project.mcp_port)
        if identity is None:
            pending = projects.launched_editors(project)
            if pending:
                identity = _wait_ready(project, pending[0], deadline)
            else:
                identity = _identity_or_free_port(project, deadline)
                if identity is None:
                    pid, log, launched_at = _launch(project, deadline)
                    identity = _wait_ready(project, pid, deadline, (log, launched_at))
        identity = _require_agent(identity, project)
        _hide(identity["pid"])
        _within(deadline, "hiding the editor")
    print(f"{project.name} editor ready (pid {identity['pid']}, MCP {project.mcp_url})")
    return 0


def stop(project):
    identity = mcp.editor_identity(project.mcp_port)
    if identity is None or not projects.is_agent_identity(identity, project):
        candidates = projects.launched_editors(project)
        if candidates:
            sys.exit(f"no agent-mode {project.name} editor answers on MCP {project.mcp_port}; "
                     f"processes launched by ue: {candidates} (stop them with kill <pid> after checking)")
        print(f"no agent-mode {project.name} editor is running")
        return 0
    pid = identity["pid"]
    if not _signal(pid, projects.is_any_editor_process):
        sys.exit(f"pid {pid} answered as the editor but could not be signalled")
    end = time.monotonic() + 120
    while projects.is_any_editor_process(pid):
        if time.monotonic() >= end:
            sys.exit(f"pid {pid} still running 120 s after SIGTERM")
        time.sleep(1)
    print(f"{project.name} editor stopped (pid {pid})")
    return 0
