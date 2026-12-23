# PIE 멀티플레이 검증

기본 흐름은 SKILL.md 에 있다. 인자 전체는 `scripts/ueagent/pie.py` 를 읽는다.

## 함수

- `world` 는 PIE 인스턴스 번호다. 전용 서버가 0(숨은 월드 `UEDPIE_0`), 클라이언트가 1..N 이다.
- `pie.start '{"clients":2}'` 는 전용 서버 PIE(`PIE_CLIENT`, 한 프로세스)를 띄우고, 모든 월드에 플레이어 수만큼 PlayerState 가 붙은 폰이 보일 때 끝난다. `"level":"/Game/<경로>/<맵>"` 을 주면 그 레벨을 먼저 연다. 이미 열린 레벨이면 그대로 쓰고, 다른 레벨에 저장 안 한 변경이 있으면 열지 않고 오류를 낸다(시작 인자의 맵 경로는 [editor.md](editor.md)).
- `pie.state` 는 월드별 폰 상태를 준다. `pie.props '{"names":"<프로퍼티>","world":0}'` 는 프로퍼티를 읽는다. `pie.console '{"command":"stat unit","world":1}'` 은 월드별 콘솔 명령이다.
- `pie.press` 는 `action`(Enhanced Input 액션)이나 `key` 를 `seconds` 동안 누르고 월드별 이동 거리(`moved_cm`)를 돌려준다. 누르는 동안 상태를 보려면 `press` 를 백그라운드로 돌리고 `props` 를 따로 부른다. MCP 는 동시 호출을 받는다.
- `pie.sync` 는 정지 뒤 플레이어마다 서버 대비 최대 위치 차이(cm)를 준다.
- `pie.bones '{"bone":"hand_r","world":1}'` 는 폰과 자식 액터의 모든 스켈레탈 메시에서 그 뼈의 월드 좌표를 준다. 리타깃·부착이 따라오는지 좌표로 본다. 리더 포즈에 없는 뼈는 `location: null` 과 이유를 준다.
- 폰이 없는 레벨(메뉴 등)은 `pie.start` 에 `"pawns":false` 를 준다. 싱글은 `"net_mode":"PIE_STANDALONE"`, 월드 번호는 0 이다.
- UMG 화면: `ui.tree` 는 보이는 글자, 버튼(활성 여부), 입력 칸, 선택 칸을 준다. `ui.click '{"label":"시작","world":0}'` 는 글자가 같은 버튼을 누른다. 일부만 줄 때는 `"exact":false` 를 준다. `ui.type '{"text":"...","index":0,"commit":true}'` 는 입력 칸에 넣는다. 꺼진 버튼과 칸은 오류다. 위젯 이벤트를 직접 부르므로 Slate 의 입력 검사는 거치지 않는다.
- 캡처와 녹화(`pie.capture`, `pie.shot`, `pie.record_start`)는 [capture-perf.md](capture-perf.md) 를 본다.

## 함정

- 같은 에디터에서 PIE 를 다시 시작하면 PlayerId 가 이어서 늘어난다(256, 257 다음 실행은 258, 259). 값은 실행마다 `pie.state` 로 확인한다.
- 시뮬레이티드 프록시는 보간 중이라 움직이는 동안 서버와 위치가 다르다. 입력을 멈추고 1초쯤 뒤에 비교한다.
- `InputToolset.ApplyInput` 은 다른 프로세스의 PIE 클라이언트에 닿지 않는다(그래서 `run_under_one_process`). OS 키 입력과 WidgetExecutor 키 입력은 화면 밖 PIE 의 게임 입력에 닿지 않는다.
- `ApplyInput` 을 직접 부를 때는 항목마다 액션(`refPath`)이나 키(`keyName`)와 0 이 아닌 값을 준다. `durationSeconds` 동안 누르고 뗀 뒤 끝난다.
- 뼈 좌표: `does_socket_exist`, `get_socket_location`, `get_bone_transform(이름)` 은 같은 이름의 소켓과 런타임 소켓 오버라이드를 먼저 본다. 뼈만 읽으려면 `transform_from_bone_space(이름, Vector(), Rotator())` 를 쓴다. 리더 포즈를 따르고, 리더에 없는 뼈는 원점이 나온다.
- 직접 스크립트에서 폰을 셀 때 클라이언트 월드의 SpectatorPawn 을 뺀다. 시작 직후에는 PlayerState 가 아직 복제되지 않아 `player_id` 가 None 일 수 있다.

- 지운 위젯은 GC 전까지 `ObjectIterator` 에 남는다. `ui.*` 는 부를 때마다 GC 를 돌린다. 직접 셀 때도 먼저 `SystemLibrary.collect_garbage()` 를 부르고 한 프레임 기다린다.

## 직접 쓰는 코드

```python
worlds = unreal.EditorLevelLibrary.get_pie_worlds(True)
server = [w for w in worlds if unreal.GameplayStatics.get_game_mode(w)][0]
pawn = unreal.GameplayStatics.get_player_pawn(world, 0)
player_id = pawn.get_editor_property("player_state").get_editor_property("player_id")
```

카메라를 다른 폰 쪽으로 돌리기(녹화 구도):

```python
manager = unreal.GameplayStatics.get_player_camera_manager(world, 0)
look = unreal.MathLibrary.find_look_at_rotation(manager.get_camera_location(), target.get_actor_location())
unreal.GameplayStatics.get_player_controller(world, 0).set_control_rotation(unreal.Rotator(roll=0.0, pitch=look.pitch - 5.0, yaw=look.yaw))
```

블루프린트 구조체 변수는 꺼내서 고친 뒤 다시 넣는다:

```python
state = pawn.get_editor_property("CharacterInputState")
state.set_editor_property("wants_to_aim", True)
pawn.set_editor_property("CharacterInputState", state)
pawn.call_method("UpdateInputState_Server", (state,))
```
