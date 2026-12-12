import base64
import functools
import http.client
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

PYTHON_TOOLSET = "editor_toolset.toolsets.python_scripting.PythonScriptingTools"
AGENT_DIR = Path(__file__).resolve().parent.parent / "ueagent"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
INITIALIZE = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
    "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "unreal-agent-kit", "version": "1"}}}
IDENTITY_SCRIPT = ("import os\nimport unreal\n"
                   "{'pid': os.getpid(), 'command_line': unreal.SystemLibrary.get_command_line(),"
                   " 'project': unreal.Paths.convert_relative_path_to_full(unreal.Paths.get_project_file_path())}")
SLOW_TASK = "Not run: the Unreal Editor is running a slow task"
SLOW_TASK_WAIT = 900
SLOW_TASK_POLL = 5
IDENTITY_TIMEOUT = 30


class EditorBusy(Exception):
    pass


def _headers(state):
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    if state.get("session"):
        headers["Mcp-Session-Id"] = state["session"]
    if state.get("version"):
        headers["MCP-Protocol-Version"] = state["version"]
    return headers


def _parse(body, content_type):
    if "text/event-stream" in content_type:
        messages = [json.loads(line[5:]) for line in body.splitlines() if line.startswith("data:")]
        reply = messages[-1] if messages else {}
    else:
        reply = json.loads(body) if body.strip() else {}
    if not isinstance(reply, dict):
        raise ValueError(f"not a JSON-RPC object: {body[:200]!r}")
    return reply


def _request(url, payload, state, timeout):
    request = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=_headers(state), method="POST")
    with OPENER.open(request, timeout=timeout) as response:
        state["session"] = response.headers.get("Mcp-Session-Id") or state.get("session")
        return _parse(response.read().decode(), response.headers.get("Content-Type", ""))


def _post(url, payload, state):
    try:
        return _request(url, payload, state, 600)
    except urllib.error.HTTPError as error:
        sys.exit(f"HTTP {error.code}: {error.read().decode(errors='replace')}")
    except urllib.error.URLError as error:
        sys.exit(f"cannot reach {url}: {error.reason} (start the editor with `ue editor`)")
    except ValueError as error:
        sys.exit(f"bad MCP reply from {url}: {error}")


def _close(url, state):
    if not state.get("session"):
        return
    request = urllib.request.Request(url, headers=_headers(state), method="DELETE")
    try:
        OPENER.open(request, timeout=10).close()
    except OSError:
        pass


def _unwrap(text):
    try:
        value = json.loads(text)
    except ValueError:
        return text
    if isinstance(value, dict) and set(value) == {"returnValue"}:
        inner = value["returnValue"]
        return inner if isinstance(inner, str) else json.dumps(inner, ensure_ascii=False)
    return text


def _texts(result):
    return [_unwrap(item["text"]) for item in result.get("content", []) if item.get("type") == "text"]


def _result(reply):
    result = reply.get("result")
    if not isinstance(result, dict):
        raise ValueError(f"MCP reply without a result object: {json.dumps(reply)[:200]}")
    return result


def _open(url, state, post):
    version = _result(post(url, INITIALIZE, state)).get("protocolVersion")
    if not isinstance(version, str):
        raise ValueError("MCP initialize reply without a protocolVersion")
    state["version"] = version
    post(url, {"jsonrpc": "2.0", "method": "notifications/initialized"}, state)


def _refused(reply):
    result = reply.get("result")
    return (isinstance(result, dict) and result.get("isError") is True
            and any(item.get("type") == "text" and str(item.get("text", "")).startswith(SLOW_TASK)
                    for item in result.get("content", [])))


def _send_after_slow_task(send, deadline, tolerate_errors=False):
    reply = send()
    if _refused(reply):
        print("the editor is running a slow task, waiting for it to finish", file=sys.stderr)
    while _refused(reply):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        time.sleep(min(SLOW_TASK_POLL, remaining))
        if time.monotonic() >= deadline:
            break
        try:
            reply = send()
        except urllib.error.HTTPError:
            raise
        except (OSError, http.client.HTTPException):
            if not tolerate_errors:
                raise
    return reply


def _identity(url, state, deadline=None):
    payload = {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
               "params": {"name": "call_tool", "arguments": python_call(IDENTITY_SCRIPT)[1]}}

    def send():
        remaining = IDENTITY_TIMEOUT if deadline is None else deadline - time.monotonic()
        return _request(url, payload, state, max(1.0, min(IDENTITY_TIMEOUT, remaining)))
    reply = send() if deadline is None else _send_after_slow_task(send, deadline, tolerate_errors=True)
    if deadline is not None and _refused(reply):
        raise EditorBusy(f"the editor on {url} stayed busy with a slow task for {SLOW_TASK_WAIT // 60} minutes")
    result = _result(reply)
    texts = _texts(result)
    state["identity_answer"] = " ".join(texts)[:300]
    if result.get("isError") or len(texts) != 1:
        return None
    try:
        identity = json.loads(texts[0])
    except ValueError:
        return None
    valid = (isinstance(identity, dict) and isinstance(identity.get("pid"), int)
             and isinstance(identity.get("project"), str) and isinstance(identity.get("command_line"), str))
    return identity if valid else None


def editor_identity(port, wait=False):
    url = f"http://127.0.0.1:{port}/mcp"
    state = {}
    post = functools.partial(_request, timeout=IDENTITY_TIMEOUT)
    try:
        _open(url, state, post)
        return _identity(url, state, time.monotonic() + SLOW_TASK_WAIT if wait else None)
    except (OSError, http.client.HTTPException, ValueError, AttributeError, KeyError, TypeError):
        return None
    finally:
        _close(url, state)


def _save_media(item, folder):
    folder.mkdir(parents=True, exist_ok=True)
    extension = item.get("mimeType", "image/png").split("/")[-1]
    path = folder / f"{time.strftime('%Y%m%d-%H%M%S')}-{time.time_ns() % 1000000}.{extension}"
    path.write_bytes(base64.b64decode(item["data"]))
    return path


def agent_script(target, arguments):
    module, _, function = target.partition(".")
    source = AGENT_DIR / f"{module}.py"
    if not (module.isidentifier() and function.isidentifier() and source.exists()):
        sys.exit(f"run target must be <module>.<function> of a file in {AGENT_DIR}, got {target!r}")
    text = source.read_text(encoding="utf-8")
    siblings = [path for path in sorted(AGENT_DIR.glob("*.py"))
                if path != source and re.search(rf"^import {path.stem}$", text, re.MULTILINE)]
    return "\n".join([
        "import json",
        "import sys",
        "import types",
        *[line for path in siblings for line in (
            f"sys.modules[{path.stem!r}] = types.ModuleType({path.stem!r})",
            f"exec(compile({path.read_text(encoding='utf-8')!r}, 'ueagent/{path.name}', 'exec'), sys.modules[{path.stem!r}].__dict__)")],
        f"agent = types.ModuleType('ueagent.{module}')",
        f"exec(compile({text!r}, 'ueagent/{module}.py', 'exec'), agent.__dict__)",
        "agent.call_tool = call_tool",
        f"await agent.{function}(**json.loads({json.dumps(arguments)!r}))",
    ])


def python_call(content):
    return "call_tool", {"toolset_name": PYTHON_TOOLSET, "tool_name": "execute_python",
                         "arguments": {"script": {"content": content, "language": "Python"}}}


def _same_instance(identity, instance):
    from uekit import watchdog
    try:
        pid, started = (int(part) for part in instance.split(":"))
    except ValueError:
        sys.exit(f"--instance takes <pid>:<start> as printed by ue editor, got {instance!r}")
    return identity["pid"] == pid and watchdog.instance_state(pid, started) == "same"


def session(url, media_folder, request, uproject, instance=None):
    state = {}
    try:
        _open(url, state, _post)
        if request is None:
            reply = _post(url, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, state)
            print(json.dumps(reply.get("result", reply), ensure_ascii=False, indent=1))
            return 0
        deadline = time.monotonic() + SLOW_TASK_WAIT
        try:
            identity = _identity(url, state, deadline)
        except (OSError, http.client.HTTPException) as error:
            sys.exit(f"cannot reach {url}: {error} (start the editor with `ue editor`)")
        if identity is None:
            sys.exit(f"the editor on {url} did not report its project, so nothing was sent. It answered: {state.get('identity_answer')}")
        if Path(identity["project"]).resolve() != uproject:
            sys.exit(f"the editor on {url} has {identity['project']} open, not {uproject}")
        if instance is not None and not _same_instance(identity, instance):
            sys.exit(f"the editor on {url} (pid {identity['pid']}) is not instance {instance}, so nothing was sent")
        name, arguments = request
        call = {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": name, "arguments": arguments}}
        reply = _send_after_slow_task(functools.partial(_post, url, call, state), deadline)
        if "error" in reply:
            sys.exit(json.dumps(reply["error"], ensure_ascii=False))
        result = _result(reply)
    except EditorBusy as error:
        sys.exit(f"{error}, so nothing was sent")
    except ValueError as error:
        sys.exit(f"bad MCP reply from {url}: {error}")
    finally:
        _close(url, state)
    for item in result.get("content", []):
        if item.get("type") == "text":
            print(_unwrap(item["text"]))
        elif item.get("type") in ("image", "audio"):
            print(f"[{item['type']}] {_save_media(item, media_folder)}")
    return 1 if result.get("isError") else 0
