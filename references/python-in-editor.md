# 에디터 Python

`ue py <파일.py>` 와 `ue run` 은 MCP 의 PythonScriptingTools `execute_python` 으로 실행한다.

## 실행 규칙

- 스크립트는 게임 스레드에서 비동기로 돈다. 최상위 `await` 를 쓸 수 있다. 오래 걸리는 반복은 중간에 `await asyncio.sleep(0)` 으로 에디터에 틱을 돌려준다. `asyncio` 는 이미 들어 있다. 블로킹 호출(파일 대기, 동의 창이 뜨는 경로 접근)은 에디터 전체를 멈춘다.
- 마지막 식이 결과다. 문자열은 그대로, 그 밖의 값은 JSON 이다(언리얼 객체·클래스는 경로, 구조체는 객체, 열거형은 이름). 구조체 필드 이름은 camelCase 로 나온다(`wants_to_aim` 이 `wantsToAim`).
- `print` 는 에디터 로그(LogPython)로만 간다.
- 실행 전 검사에서 거부되는 것: 최상위가 아닌 import, `from x import *`, `time.sleep`, `subprocess.run/call/check_*`, `urllib.request.urlopen`, `requests.*`, `socket.create_connection`. 대신 `asyncio.sleep`, `asyncio.create_subprocess_exec` 를 쓴다.
- 다른 MCP 도구는 `await call_tool("<툴셋>.<도구>", 인자=값)` 으로 부른다. 결과의 객체 참조는 `{"refPath": 경로}` 다.
- Python 이 부른 엔진 함수 안에서 블루프린트 스크립트 경고가 나면 RuntimeError 로 올라온다. 경고를 낸 블루프린트가 다른 에셋이어도 같다.

## API 찾기

API 이름은 추측하지 않는다.

```bash
ue call call_tool '{"toolset_name":"editor_toolset.toolsets.python_scripting.PythonScriptingTools","tool_name":"search_symbols","arguments":{"pattern":"local_player_subsystem","max_results":10}}'
ue call call_tool '{"toolset_name":"editor_toolset.toolsets.python_scripting.PythonScriptingTools","tool_name":"get_symbol","arguments":{"name":"InputToolset"}}'
rg -n "def make_input_action_value_of_type" Intermediate/PythonStub/unreal.py
```

- 스텁 `Intermediate/PythonStub/unreal.py`(약 43 MB)는 Python 개발자 모드(EditorPerProjectUserSettings 의 `[/Script/PythonScriptPlugin.PythonScriptPluginUserSettings] bDeveloperMode=True`)를 켜면 에디터 시작 때 생긴다.
- 툴셋 목록은 `ue call list_toolsets '{}'`, 인자 구조는 `ue call describe_tools '{"tool_names":["<전체 이름>"]}'` 다. 메타 도구 `call_tool` 은 `toolset_name`, `tool_name`, `arguments` 로 나눠 받고, 필수 인자를 빼면 거부한다.

## C++ 와 다른 이름

- `ChildActorComponent.get_child_actor` 는 없다. `get_editor_property("child_actor")` 를 쓴다.
- `PlayerState.get_player_id` 는 없다. `get_editor_property("player_id")` 를 쓴다.
- `SubsystemBlueprintLibrary` 는 Python 에 없다. `unreal.get_local_player_subsystem` 은 LocalPlayer 를 받는다.
- 블루프린트 부모는 `parent_class` 로 못 읽는다. `bp.generated_class()` 나 BlueprintToolset 을 쓴다.
- `PlayerController.get_pawn`, `k2_get_pawn` 은 없다. `get_controlled_pawn()` 을 쓴다.
- bool 프로퍼티 이름은 `b` 를 뺀다(`bFemale` 은 `female`).
- `unreal.Key(key_name="E")` 는 거부된다. `Key()` 를 만들고 `set_editor_property("key_name", "E")` 로 넣는다.
- `TSoftClassPtr` 프로퍼티는 Python 에서 `Class` 라 로드한 클래스만 받는다. 무거운 블루프린트를 로드하지 않고 경로만 넣으려면 C++ 쪽을 `FSoftClassPath` 로 두고 `unreal.SoftClassPath("<경로>_C")` 를 넣는다.

## MCP 도구 인자

- `BlueprintDslToolset.Read` 로 큰 블루프린트 전체를 읽으면 해석 못 한 노드에서 실패한다. 그래프 단위로 읽는다. 인자 이름은 `assetPath` 다.
- WidgetFinder, WidgetExecutor 는 인자를 `request` 구조체로 받는다. 게임 입력에는 InputToolset 을 쓴다.

## 도우미 추가

`scripts/ueagent/<모듈>.py` 에 `async def` 함수를 둔다. `ue run <모듈>.<함수> '<json>'` 이 json 을 키워드 인자로 넘긴다.

- 모듈은 호출마다 새로 실행된다. 전역 상태를 호출 사이에 남기지 않는다. 이어지는 작업은 id 를 돌려주고 다음 호출이 받는다(`record_start` → `record_stop`).
- 같은 폴더의 모듈은 `import <이름>` 줄로 부른다. `ue run` 이 그 모듈을 함께 보낸다.
- 다른 MCP 도구가 필요하면 모듈의 `call_tool` 을 쓴다. `ue run` 이 실제 함수로 바꿔 넣는다.
- 돌려주는 값은 dict 로 둔다. 좌표는 소수 첫째 자리로 줄여 출력을 짧게 한다.
