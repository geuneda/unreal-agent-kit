# 에디터 Python

`ue py <파일.py>` 와 `ue run` 은 MCP 의 PythonScriptingTools `execute_python` 으로 실행한다.

## 실행 규칙

- 스크립트는 비동기로 돈다. 최상위 `await` 를 쓸 수 있다. 오래 걸리는 반복은 중간에 `await asyncio.sleep(0)` 으로 에디터에 틱을 돌려준다. `asyncio` 는 이미 들어 있다.
- 마지막 식이 결과다. 문자열은 그대로, 그 밖의 값은 JSON 이다(언리얼 객체·클래스는 경로, 구조체는 객체, 열거형은 이름).
- `print` 는 에디터 로그(LogPython)로만 간다.
- 실행 전 검사에서 거부되는 것: 최상위가 아닌 import, `from x import *`, `time.sleep`, `subprocess.run/call/check_*`, `urllib.request.urlopen`, `requests.*`, `socket.create_connection`. 대신 `asyncio.sleep`, `asyncio.create_subprocess_exec` 를 쓴다.
- 다른 MCP 도구는 `await call_tool("<툴셋>.<도구>", 인자=값)` 으로 부른다. 결과의 객체 참조는 `{"refPath": 경로}` 다.
- 게임 스레드에서 돈다. 블로킹 호출(파일 대기, 동의 창이 뜨는 경로 접근)은 에디터 전체를 멈춘다.

## API 찾기

```bash
ue call call_tool '{"toolset_name":"editor_toolset.toolsets.python_scripting.PythonScriptingTools","tool_name":"search_symbols","arguments":{"pattern":"local_player_subsystem","max_results":10}}'
ue call call_tool '{"toolset_name":"editor_toolset.toolsets.python_scripting.PythonScriptingTools","tool_name":"get_symbol","arguments":{"name":"InputToolset"}}'
rg -n "def make_input_action_value_of_type" Intermediate/PythonStub/unreal.py
```

툴셋과 도구 목록은 `ue call list_toolsets '{}'`, 인자 구조는 `ue call describe_tools '{"tool_names":["<전체 이름>"]}'`.

## 자주 쓰는 코드

PIE 월드와 서버:

```python
worlds = unreal.EditorLevelLibrary.get_pie_worlds(True)
server = [w for w in worlds if unreal.GameplayStatics.get_game_mode(w)][0]
```

월드에서 플레이어와 PlayerId:

```python
pawn = unreal.GameplayStatics.get_player_pawn(world, 0)
player_id = pawn.get_editor_property("player_state").get_editor_property("player_id")
```

카메라를 다른 폰 쪽으로 돌리기(녹화 구도):

```python
manager = unreal.GameplayStatics.get_player_camera_manager(world, 0)
look = unreal.MathLibrary.find_look_at_rotation(manager.get_camera_location(), target.get_actor_location())
unreal.GameplayStatics.get_player_controller(world, 0).set_control_rotation(unreal.Rotator(roll=0.0, pitch=look.pitch - 5.0, yaw=look.yaw))
```

월드별 콘솔 명령:

```python
unreal.SystemLibrary.execute_console_command(world, "stat unit")
```

블루프린트 변수 읽기와 쓰기(블루프린트 구조체는 꺼내서 고친 뒤 다시 넣는다):

```python
state = pawn.get_editor_property("CharacterInputState")
state.set_editor_property("wants_to_aim", True)
pawn.set_editor_property("CharacterInputState", state)
pawn.call_method("UpdateInputState_Server", (state,))
```

블루프린트 클래스 기본값(직접 할 때):

```python
bp = unreal.load_asset("/Game/<경로>/BP_X")
cdo = unreal.get_default_object(bp.generated_class())
bp.modify()
cdo.modify()
cdo.set_editor_property("default_pawn_class", unreal.load_asset("/Game/<경로>/BP_Pawn").generated_class())
unreal.BlueprintEditorLibrary.compile_blueprint(bp)
unreal.EditorAssetLibrary.save_loaded_asset(bp, only_if_is_dirty=False)
```

PIE 시작과 종료(`pie.start` 가 하는 일):

```python
settings = unreal.get_default_object(unreal.LevelEditorPlaySettings)
settings.set_editor_property("play_net_mode", unreal.PlayNetMode.PIE_CLIENT)
settings.set_editor_property("play_number_of_clients", 2)
settings.set_editor_property("run_under_one_process", True)
await call_tool("EditorToolset.EditorAppToolset.StartPIE", options={"playMode": "PlayMode_InViewPort"})
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()
```

## 도우미 추가

`scripts/ueagent/<모듈>.py` 에 `async def` 함수를 둔다. `ue run <모듈>.<함수> '<json>'` 이 json 을 키워드 인자로 넘긴다.

- 모듈은 호출마다 새로 실행된다. 전역 상태를 호출 사이에 남기지 않는다. 이어지는 작업은 id 를 돌려주고 다음 호출이 받는다(`record_start` → `record_stop`).
- 다른 MCP 도구가 필요하면 모듈의 `call_tool` 을 쓴다. `ue run` 이 실제 함수로 바꿔 넣는다.
- 돌려주는 값은 dict 로 둔다. 좌표는 소수 첫째 자리로 줄여 출력을 짧게 한다.
