import glob
import hashlib
import json
import os
import platform
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

MAC = platform.system() == "Darwin"
MCP_SECTION = "[/Script/ModelContextProtocol.ModelContextProtocolSettings]"
ENGINE_PATTERNS = ("/Users/Shared/Epic Games/UE_{v}", "/Volumes/*/Epic Games/UE_{v}", "C:/Program Files/Epic Games/UE_{v}")


@dataclass(frozen=True)
class Project:
    uproject: Path
    engine: Path
    mcp_port: int

    @property
    def name(self):
        return self.uproject.stem

    @property
    def folder(self):
        return self.uproject.parent

    @property
    def mcp_url(self):
        return f"http://127.0.0.1:{self.mcp_port}/mcp"


def _find_uproject():
    explicit = os.environ.get("UE_PROJECT")
    if explicit:
        return Path(explicit).resolve()
    here = Path.cwd().resolve()
    for folder in (here, *here.parents):
        found = sorted(folder.glob("*.uproject"))
        if len(found) > 1:
            sys.exit(f"several .uproject files in {folder}, set UE_PROJECT")
        if found:
            return found[0]
    sys.exit("no .uproject in this folder or above it, set UE_PROJECT")


def _find_engine(uproject):
    explicit = os.environ.get("UE_ROOT")
    if explicit:
        return Path(explicit)
    version = json.loads(uproject.read_text(encoding="utf-8")).get("EngineAssociation", "")
    for pattern in ENGINE_PATTERNS:
        for match in sorted(glob.glob(pattern.format(v=version))):
            if Path(match, "Engine").is_dir():
                return Path(match)
    sys.exit(f"Unreal Engine {version!r} not found in {[p.format(v=version) for p in ENGINE_PATTERNS]}, set UE_ROOT")


def _mcp_port(folder):
    ini = folder / "Config" / "DefaultEditorPerProjectUserSettings.ini"
    section = None
    for line in ini.read_text(encoding="utf-8").splitlines() if ini.exists() else []:
        line = line.strip()
        if line.startswith("["):
            section = line
        elif section == MCP_SECTION and line.startswith("ServerPortNumber="):
            return int(line.split("=", 1)[1])
    return 8000


def load():
    uproject = _find_uproject()
    return Project(uproject, _find_engine(uproject), _mcp_port(uproject.parent))


def build_script(project):
    return project.engine / ("Engine/Build/BatchFiles/Mac/Build.sh" if MAC else "Engine/Build/BatchFiles/Build.bat")


def build_platform():
    return "Mac" if MAC else "Win64"


def editor_app(project):
    return project.engine / "Engine/Binaries/Mac/UnrealEditor.app"


def editor_binary(project):
    if MAC:
        return editor_app(project) / "Contents/MacOS/UnrealEditor"
    return project.engine / "Engine/Binaries/Win64/UnrealEditor.exe"


def cmd_binary(project):
    return project.engine / ("Engine/Binaries/Mac/UnrealEditor-Cmd" if MAC else "Engine/Binaries/Win64/UnrealEditor-Cmd.exe")


def log_folder(project, game=False):
    if MAC:
        return Path.home() / "Library/Logs" / (project.name if game else f"Unreal Engine/{project.name}Editor")
    return project.folder / "Saved/Logs"


def editor_log(project):
    return log_folder(project) / f"{project.name}.log"


def _project_key(project):
    return hashlib.sha1(str(project.uproject).encode()).hexdigest()[:12]


def launch_marker(project):
    return f"-UeAgentKit={_project_key(project)}-"


def agent_log(project):
    return log_folder(project) / f"{project.name}-agent-{_project_key(project)}.log"


def _ps(*arguments):
    return subprocess.run(["ps", "-ww", *arguments], capture_output=True, text=True).stdout


def _executable(pid):
    return _ps("-o", "comm=", "-p", str(pid)).strip()


def is_editor_process(pid, project):
    return MAC and _executable(pid) == os.path.realpath(editor_binary(project))


def is_any_editor_process(pid):
    return MAC and _executable(pid).endswith("/MacOS/UnrealEditor")


def _opens_project(project, arguments):
    if arguments.startswith(f"{project.uproject} "):
        return True
    first = arguments.split(" ", 1)[0]
    return Path(os.path.realpath(project.engine / "Engine/Binaries/Mac" / first)) == project.uproject


def launched_editors(project, marker=None):
    if not MAC:
        return []
    marker = marker or launch_marker(project)
    executable = f"{os.path.realpath(editor_binary(project))} "
    pids = []
    for line in _ps("-ax", "-o", "pid=,command=").splitlines():
        pid, _, command = line.strip().partition(" ")
        command = command.strip()
        if (pid.isdigit() and marker in command and command.startswith(executable)
                and _opens_project(project, command[len(executable):])):
            pids.append(int(pid))
    return [pid for pid in pids if is_editor_process(pid, project)]


def is_agent_identity(identity, project):
    switches = identity["command_line"].lower().split()
    return (Path(identity["project"]).resolve() == project.uproject and "-agentmode" in switches
            and not any(switch in ("-game", "-server") or switch.startswith("-run=") for switch in switches))


def instance_log(pid):
    try:
        return Path(json.loads((instances_folder() / f"{pid}.json").read_text(encoding="utf-8"))["log"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def instances_folder():
    if MAC:
        return Path.home() / "Library/Application Support/Epic/UnrealEngine/Instances"
    return Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "UnrealEngine/Instances"
