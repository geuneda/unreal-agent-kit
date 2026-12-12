# 교훈

언리얼 5.9 를 에이전트로 다루며 시간을 잃은 문제와 해결이다. 항목마다 증상, 원인, 해결 순서다.
목차를 보고 지금 작업 분야의 절만 읽는다.

1. 에디터 실행과 제어
2. MCP 와 에디터 Python
3. PIE, 네트워크, 입력
4. 캡처, 렌더, 성능
5. 빌드와 C++
6. Game Animation Sample, MetaHuman
7. 셸

## 1. 에디터 실행과 제어

- 창을 숨기거나(osascript) `open -j` 로 띄우면 PIE 렌더 상태가 갱신되지 않는다. 캡처가 멈춘 화면이 되고 `CaptureGameViewport` 는 "no drawable area" 를 낸다. `-AgentMode` 로 띄운다. AgentMode 는 창 없이 화면 밖에서 렌더하고(`-RenderOffScreen`) 대화상자를 기본값으로 닫는다.
- 사용자가 Launcher 로 연 다른 에디터가 MCP 기본 포트 8000 을 쓴다. 프로젝트마다 `ServerPortNumber` 를 다르게 둔다. `open -a` 는 `-n` 이 없으면 이미 열린 앱을 다시 쓴다.
- 에디터를 닫은 직후 다시 띄우면 MCP 포트가 남아 "HttpListener unable to bind" 로 실패한다. 포트가 빌 때까지 기다린다(`ue editor` 가 한다).
- MCP 는 엔진 초기화가 끝나기 전에도 응답한다. 준비 판정은 로그의 `(Engine Initialization) Total time` 과 MCP 응답을 함께 본다.
- macOS 개인정보 보호(TCC): 에디터가 `~/Documents`, `~/Desktop`, `~/Downloads` 의 파일을 읽으면 보이지 않는 동의 창을 기다리며 게임 스레드가 멈춘다. 에디터가 그 폴더를 읽게 하지 않는다. `ue run` 은 도우미 소스를 스크립트에 담아 보낸다.
- 에디터가 멈추면 `sample <pid> 2 -file <파일>` 로 GameThread 스택을 본다. 프레임 번호(로그의 `[ 238]` 자리)가 늘지 않으면 게임 스레드가 막힌 것이다.
- 엔진 인스턴스 기록 `~/Library/Application Support/Epic/UnrealEngine/Instances/<pid>.json` 에 pid, kind, project, log, result 경로가 있다. 하지만 엔진 초기화가 끝난 뒤(OnPostEngineInit)에야 써지고, 5.9 맥에서는 `ready` 와 `ports` 가 비어 있으며, 강제 종료 뒤에는 남은 파일의 pid 를 다른 프로세스가 다시 쓸 수 있다. `ps` 의 커맨드라인은 인자 경계가 없는 문자열이라 신원 판정에도 맞지 않는다. 그래서 `ue` 는 MCP 로 에디터 Python 에 pid, 열린 `.uproject`, 엔진 커맨드라인(`unreal.SystemLibrary.get_command_line()`)을 물어 신원을 확인한다. 직접 띄운 프로세스는 고유 표시 인자(`-UeAgentKit=<프로젝트 해시>-<난수>`), 실행 파일 경로, "실행 파일 + 프로젝트 경로"로 시작하는 커맨드라인으로 찾는다. 에디터의 프로젝트 전환은 커맨드라인을 새 프로세스에 물려주므로 표시 인자만으로는 부족하다. `ue stop` 은 MCP 로 신원이 확인된 에디터만 종료한다. 로그 경로는 그 pid 의 기록에서 읽는다.
- 같은 이름의 프로젝트가 동시에 뜨면 엔진은 기본 로그가 잠겨 있어 `<이름>_2.log` 를 쓴다. 로그 파일의 수정 시각으로는 어느 프로세스의 로그인지 알 수 없다. 직접 띄울 때 `-abslog` 로 프로젝트별 로그(`<이름>-agent-<해시>.log`)를 정한다. 에디터 안에서 다른 프로젝트로 전환하면 이 인자도 물려받아 로그가 섞이므로, 프로젝트를 바꿀 때는 `ue stop` 뒤 대상 프로젝트에서 `ue editor` 를 실행한다.
- 엔진이 스스로 재시작하면 프로젝트 인자가 `<엔진>/Engine/Binaries/Mac` 기준 상대 경로(`../../../../../...`)로 들어온다. 프로젝트 경로를 비교할 때는 이 기준으로 정규화한다. 엔진 `ue_instances.py` 는 맥에서 `LOCALAPPDATA="$HOME/Library/Application Support/Epic"` 를 줘야 이 폴더를 본다.
- MCP 포트만 보고 붙으면 다른 프로젝트의 에디터에 쓸 수 있다. `ue` 는 작업마다 같은 세션에서 에디터의 `.uproject` 경로를 읽어 대조한다.
- 로그 위치(맥): 에디터는 `~/Library/Logs/Unreal Engine/<프로젝트>Editor/<프로젝트>.log`, `-game` 은 `~/Library/Logs/<프로젝트>/<프로젝트>.log`. result.json 도 같은 폴더에 `UnrealEditor-<pid>.result.json` 으로 생긴다.
- 커맨드렛을 일반 에디터와 같이 돌리면 자동 복구 기록과 MCP 포트가 겹친다. `-saveddirsuffix=Batch` 와 MCP 자동 시작 끄기를 붙인다(`ue cmd` 가 한다).
- Launcher 판 엔진에는 Server 타깃이 없다. 전용 서버 빌드는 소스 빌드 엔진이 필요하다. 맥에서 Win64 로 크로스 빌드할 수 없다.

## 2. MCP 와 에디터 Python

- `execute_python` 규칙: 최상위 `await` 를 쓸 수 있다. 마지막 식이 결과다(문자열은 그대로, 나머지는 JSON). `print` 는 결과가 아니라 에디터 로그로 간다. import 는 최상위에만 둔다. `time.sleep`, `subprocess.run`, `urllib` 같은 블로킹 호출은 실행 전에 거부된다. `asyncio.sleep` 을 쓴다. 다른 도구는 `await call_tool(<전체 이름>, **인자)` 로 부른다.
- 결과는 `{"returnValue": "<JSON 문자열>"}` 로 한 번 감싸 온다. `ue` 가 풀어서 출력한다.
- 구조체 값은 JSON 에서 필드 이름이 camelCase 로 나온다(Python 의 `wants_to_aim` 이 `wantsToAim`).
- Python API 이름이 C++ 와 다르거나 없다. `ChildActorComponent.get_child_actor` 는 없고 `get_editor_property("child_actor")` 다. `PlayerState.get_player_id` 는 없고 `get_editor_property("player_id")` 다. `SubsystemBlueprintLibrary` 는 Python 에 없다(`unreal.get_local_player_subsystem` 은 LocalPlayer 를 받는다). 블루프린트 부모는 `parent_class` 로 못 읽는다(`bp.generated_class()` 나 BlueprintToolset).
- API 이름은 추측하지 않는다. `ue call call_tool` 로 PythonScriptingTools 의 `search_symbols`, `get_symbol` 을 부르거나 스텁을 검색한다.
- Python 개발자 모드(`[/Script/PythonScriptPlugin.PythonScriptPluginUserSettings] bDeveloperMode=True`, EditorPerProjectUserSettings)를 켜면 에디터 시작 때 `Intermediate/PythonStub/unreal.py`(약 43 MB)가 생긴다. `rg` 로 API 이름을 에디터 없이 찾는다.
- Python 으로 블루프린트 클래스 기본값(CDO)만 바꾸면 PIE 가 옛 값을 쓴다. `bp.modify()`, `cdo.modify()`, 값 설정, 컴파일, `save_loaded_asset(bp, only_if_is_dirty=False)` 순서로 한다(`assets.set_defaults`).
- 복제한 맵을 저장하지 않으면 `load_map` 이 None 이다. `save_asset(맵, only_if_is_dirty=False)` 뒤에 연다.
- `BlueprintDslToolset.Read` 로 큰 블루프린트 전체를 읽으면 해석 못 한 노드에서 실패한다. 그래프 단위로 읽는다. 인자 이름은 `assetPath` 다.
- WidgetFinder, WidgetExecutor 도구는 인자를 `request` 구조체로 받는다.
- 에디터 시작 직후에는 일부 도구가 "the Unreal Editor is running a slow task" 로 거부된다. 바뀐 것은 없다. 몇십 초 뒤 다시 부른다.
- 모듈 캐시: 에디터 Python 은 한 번 import 한 패키지를 들고 있다. 패키지 위치를 옮기면 `importlib.reload` 가 "spec not found" 로 실패한다. 소스를 직접 실행하면 캐시 문제가 없다.
- MCP 메타 도구 `call_tool` 은 `toolset_name`, `tool_name`, `arguments` 로 나눠 받는다(`ue call call_tool '{"toolset_name":"SceneCaptureToolset.SceneCaptureToolset","tool_name":"ListModes","arguments":{"bIncludeUnavailable":false}}'`). 스키마의 필수 인자는 빼면 거부된다.
- Python 이 부른 엔진 함수 안에서 블루프린트 스크립트 경고가 나면 Python 에 RuntimeError 로 올라온다. 경고를 낸 블루프린트가 다른 에셋이어도 같다. 예: 컴포넌트에 애님 클래스만 넣고 `compile_blueprint` 를 부르면 미리보기 인스턴스의 애님 블루프린트가 빈 `ComponentTags[0]` 를 읽어 실패한다. 서로 기대는 값은 한 번에 넣고 컴파일한다.
- 블루프린트 컴포넌트 템플릿은 `SubobjectDataSubsystem.k2_gather_subobject_data_for_blueprint` 로 찾고 `SubobjectDataBlueprintFunctionLibrary.get_associated_object` 로 꺼낸다(`get_object` 는 폐기 예정). 템플릿 이름 끝에 `_GEN_VARIABLE` 이 붙는다.

## 3. PIE, 네트워크, 입력

- 전용 서버 PIE: `LevelEditorPlaySettings` 의 `play_net_mode=PIE_CLIENT`, `play_number_of_clients`, `run_under_one_process=True`. 서버는 숨은 월드 `UEDPIE_0`, 클라이언트는 `UEDPIE_1..N` 이다.
- PIE 시작 직후에는 일부 폰의 PlayerState 가 아직 복제되지 않아 `player_id` 가 None 이다. 모든 월드에서 플레이어 수만큼 PlayerState 가 붙은 폰이 보일 때까지 기다린다.
- 클라이언트 월드에 SpectatorPawn 이 남는다. 폰 목록에서 뺀다.
- 시뮬레이티드 프록시는 보간 중이라 움직이는 동안 서버와 위치가 다르다. 입력을 멈추고 1초쯤 뒤에 비교한다.
- `InputToolset.ApplyInput`: 항목마다 액션(`refPath`)이나 키(`keyName`)와 0 이 아닌 값을 준다. `durationSeconds` 동안 누르고 뗀 뒤 끝난다. 다른 프로세스의 PIE 클라이언트에는 닿지 않는다(`run_under_one_process`). 화면 밖 PIE 에서 WidgetExecutor 키 입력은 게임 입력까지 가지 않았다.
- MCP 는 동시 호출을 받는다. 입력을 누른 채 상태를 읽으려면 입력 호출을 백그라운드로 두고 읽기 호출을 따로 보낸다.
- 같은 에디터에서 PIE 를 다시 시작하면 PlayerId 가 이어서 늘어난다(256, 257 다음 실행은 258, 259). PlayerId 로 고르는 값은 실행마다 달라진다. 검증은 `pie.state` 의 실제 값으로 한다.
- 뼈 좌표: `does_socket_exist`, `get_socket_location`, `get_bone_transform(이름)` 은 모두 같은 이름의 소켓을 먼저 찾는다(`GetBoneTransform` 이 `GetSocketTransform` 을 부른다). 컴포넌트의 런타임 소켓 오버라이드도 먼저 적용된다. 뼈만 읽으려면 `transform_from_bone_space(이름, Vector(), Rotator())` 를 쓴다. 뼈 인덱스로 계산하고 리더 포즈를 따른다. 리더에 없는 뼈는 원점이 나온다. `pie.bones` 는 이때 `location: null` 과 이유를 준다.

## 4. 캡처, 렌더, 성능

- AgentMode 가 아닌 화면 밖 캡처 한 장은 TSR 이력이 없어 디더 노이즈가 낀다. AgentMode 의 `Agent.Capture` 와 녹화는 깨끗하다.
- 콘솔 `Agent.Capture <이름>` 은 `Saved/Agent/<이름>.png` 와 `.json` 을 쓴다. 이름은 `[A-Za-z0-9_.-]` 만 쓴다. 어느 월드에서 실행해도 첫 게임 뷰포트(`GEngine->GameViewport`)만 찍는다. 두 클라이언트 캡처가 같은 그림으로 나와서 알았다.
- 다른 PIE 월드, 정해진 카메라는 `SceneCaptureToolset.Capture` 다(월드, 카메라 위치·회전·FOV, 모드 `FinalImage`). 에디터 Python 의 `call_tool` 결과 `image.data` 에 PNG 가 base64 로 온다(`pie.shot`). 시간 누적이 없어 그림자에 점 노이즈가 낀다. 외형 확인에는 충분하다.
- `-AgentPerf=<초>` 는 `Saved/Agent/<이름>.perf.json` 에 frame, game, render, gpu 의 avg, p50, p95, p99, max(ms)를 쓴다. `ue game` 이 끝나면 한 줄로 요약한다.
- 성능 실행 중 실제 마우스가 게임 시점을 돌린다. `DefaultViewportMouseCaptureMode=NoCapture` 를 ini 덮어쓰기로 준다(`ue game` 이 한다).
- 뷰포트 녹화는 `Saved/Recordings` 에 쌓이고 오래된 것부터 지워진다. 남길 영상은 옮긴다.
- 영상 한 장 요약: `ffmpeg -i <영상.mp4> -vf "fps=2,scale=480:-1,tile=4x3" -frames:v 1 <요약.png>`.

## 5. 빌드와 C++

- 기능 폴더 include(`"Game/MyGameMode.h"`)를 못 찾으면 Build.cs 에 `PublicIncludePaths.Add(ModuleDirectory);` 를 넣는다.
- clangd 가 언리얼 헤더를 몰라 가짜 오류를 낸다. `ue compdb`(약 3초, 프로젝트 소스만)를 실행하면 진단이 정확해진다. `.cpp` 를 새로 추가하면 빌드를 한 번 한 뒤 다시 실행한다. 생성 파일 `compile_commands.json` 은 git 에서 뺀다.
- 맥에는 Live Coding 이 없다. C++ 클래스를 바꾸면 에디터를 닫고 빌드한 뒤 다시 연다.
- 에디터 시작 로그의 `LogAutomationTest: Condition failed` 14건(TextureGraph)은 엔진 쪽 잡음이다. 정상 실행 로그를 하나 남겨 `--baseline` 으로 거른다.
- 첫 실행은 셰이더와 DDC 때문에 몇 분 걸린다(대형 샘플 3분 이상). 샘플이 주는 DDC 팩(`DerivedDataCache/Compressed.ddp`)을 같이 복사하면 줄어든다.

## 6. Game Animation Sample, MetaHuman

- GASP 의 `AC_VisualOverrideManager` 는 클라이언트에서 GameMode 를 못 찾아 외형을 None 으로 되돌린다. 멀티플레이 외형 교체는 자체 복제 컴포넌트로 한다.
- GASP 캐릭터의 입력 상태(`CharacterInputState`)는 서버 RPC `UpdateInputState_Server` 로 서버에 간다.
- GASP 원본 블루프린트는 고치지 않고 자식 블루프린트로 쓴다. 원본을 git 에서 빼면 다른 기기와 어긋나기 때문이다.
- `-game` 실행에서 GASP 의 에디터 유틸리티 위젯(`EUW_*`)이 LogBlueprint 오류를 낸다. 게임과 무관하다. baseline 으로 거른다.
- MetaHuman Creator 와 MetaHumanGenerator 툴셋은 "MetaHuman Creator Core Data" 옵션 콘텐츠(Launcher 의 엔진 옵션)가 있어야 동작한다. 없으면 로그에 `MetaHuman Optional Content folder not found` 가 찍힌다.
- MetaHuman 툴셋(`metahuman_toolset.metahuman.MetaHumanToolset`)은 만들기, 편집 세션, 체형, 피부 톤, 눈 색만 한다. 게임용 액터 조립은 `MetaHumanCharacterEditorSubsystem` 의 `try_add_object_to_edit` 뒤 `build_meta_human(캐릭터, MetaHumanCharacterEditorBuildParameters)` 다(파이프라인 종류·품질, 출력 경로, 공용 폴더).
- 얼굴 리그(`request_auto_rigging`)와 고해상도 텍스처(`request_texture_sources`)는 MetaHuman 클라우드 요청이다. Launcher 없이 띄운 에디터도 저장된 로그인을 쓴다. 상태는 `unreal.new_object(unreal.MetaHumanIdentity).is_logged_in_to_service()` 로 본다.
- 프리셋은 `/MetaHumanCharacter/Optional/Presets/<이름>` 에 29개 있다. 복제만 하면 `build_meta_human` 이 "리깅되지 않음", 이어서 "텍스처 없음"으로 거부한다. 리그와 텍스처를 받은 뒤 빌드한다(`metahuman.from_preset`).
- `build_meta_human` 은 결과를 돌려주지 않는다. 실패는 로그로만 알린다(`LogMetaHumanCharacterEditor: Error:`, 메시지 로그 `MetaHuman` 이 출력 로그에 `MetaHuman: Error:` 로 복사된다). 액터 블루프린트를 먼저 쓰고 기존 블루프린트를 재사용하므로 컴포넌트 검사로는 재빌드 실패를 못 잡는다. 호출 전후로 `FLUSHLOG` 뒤 `Engine.LogSubsystem.GetLogEntries`(pattern)로 오류 줄 수를 비교한다. 엔진 호출 중 블루프린트 오류는 Python 예외로 따로 올라온다(공용 폴더 오류는 MetaHuman 로그로는 "성공"이었다). 생성 블루프린트의 컴파일 실패는 메시지 로그에 Warning 으로만 남으므로 저장 전에 `BP_<이름>` 을 컴파일해 본다. 리그·텍스처 클라우드 요청의 실패도 `CS_Fail` 알림이 `LogMetaHumanCharacterEditor: Error:` 를 남겨서 같은 방법으로 잡는다.
- 리그 상태(`GetRiggingState`)는 Python 에 없다. 고해상도 텍스처 여부는 `get_editor_property("has_high_resolution_textures")` 로 읽는다(메서드처럼 부르면 TypeError). 이 표시는 얼굴이나 몸 텍스처 한쪽만 받아도 true 가 되므로 완료 판정에 쓰지 않는다. `can_build_meta_human` 은 리그와 이 표시를 함께 본다. 빠진 텍스처를 그대로 조립하면 엔진이 몸 텍스처를 기본값으로 채운다.
- 텍스처 완료 판정: `synthesized_face_textures_info` 와 `high_res_body_textures_info`(저장되는 정보)의 `size_x` 를 `skin_settings.desired_texture_sources_resolutions` 와 비교한다. 엔진 `NeedsToDownloadTextureSources` 는 대표 8종만 보지만, 다운로드는 얼굴 9종과 몸 11종을 요청하고 한 장이 실패해도 나머지를 저장한다. 그래서 요청하는 20종을 모두 본다(대응표는 `RequestTextureSources`, 애니메이션 맵 6종은 `face_animated_maps`, 속옷·가슴 맵은 몸 albedo·normal·cavity·masks). 해상도 enum 값이 픽셀 수다(`RES2K.value == 2048`). 프리셋은 얼굴 1024 에 몸 정보가 없다. `from_preset` 은 텍스처가 다 받아진 뒤에만 리그 누락을 판단하고, `build` 는 빠진 텍스처가 있으면 시작하지 않는다.
- 리그를 다시 요청하면 기존 얼굴 DNA(블렌드셰이프 포함)를 바꾼다. 리그된 캐릭터를 재개해도 다시 리깅하지 않게 한다.
- 에디터 설정 Save on Compile 이 Always 나 On Success 면 엔진이 조립 중 생성 블루프린트를 컴파일하면서 저장한다. `BlueprintEditorSettings` 는 Python 에 노출되지 않는다. `find_object` 로 얻은 CDO 에서 C++ 이름(`SaveOnCompile`)으로 읽어도 enum 이 노출되지 않아 변환에 실패한다. ini 는 계층(사용자 `Config/UserEditorPerProjectUserSettings.ini` 포함)과 실행 중 변경 때문에 현재 값과 다를 수 있다. 콘솔 `GET BlueprintEditorSettings SaveOnCompile` 이 현재 CDO 값을 카테고리 없이 로그에 쓴다(`[시각][프레임]SoC_Never`). 실행 전후 로그 줄 수를 비교해 읽는다. 에디터에서는 `SET` 명령이 막혀 있다("Set commands not allowed in the editor"). `build` 는 Never 가 아니면 시작하지 않는다.
- `build_meta_human` 에 이름(`name_override`)을 비우면 엔진은 캐릭터 에셋 이름을 쓴다(`BP_MHC_<이름>`). `build` 도 같은 이름으로 결과를 찾는다.
- `try_add_object_to_edit` 로 등록한 캐릭터는 끝나면 `remove_object_to_edit` 로 푼다. 등록은 편집 데이터와 얼굴 텍스처 합성 모델을 에디터에 붙잡아 둔다.
- `BlueprintEditorLibrary.compile_blueprint` 는 성공 여부(bool)를 돌려준다. 실패면 저장하지 않는다.
- MetaHumanCharacter 원본 에셋(`MHC_*`)은 하나에 115~120 MB 다. GitHub 파일 한도 100 MB 를 넘는다. git 에서 빼고, 필요하면 `from_preset` 으로 다시 만든다. 조립 결과(블루프린트와 메시)는 파일마다 50 MB 아래다. 조립 결과는 원본 에셋을 참조하지 않는다.
- 조립 결과는 플러그인 콘텐츠(`/MetaHumanCharacter/...`)와 Core Data 옵션 콘텐츠(그룸 텍스처, 기본 의상 머티리얼)를 참조한다. 모든 기기에 Core Data 가 있어야 한다.
- `build_meta_human` 의 `common_folder_path` 에 프로젝트 폴더를 주면 엔진 ControlRig 오류(`Face_ControlBoard_CtrlRig` 의 "Cannot break link ...")로 실패했다. 비워 둔다. 공용 폴더를 주면 엔진이 공용 에셋을 그 폴더에 복제하고 조립 결과가 복제본을 참조하므로, 캐릭터 폴더와 함께 그 폴더도 저장해야 한다. 키트 `build` 는 공용 폴더를 받지 않는다. 설정 줄 읽기는 `-NOLOGTIMES` 실행처럼 시각 접두사가 없는 줄도 받는다.
- 5.9 조립 결과의 컴포넌트는 Face(애님 `ABP_Face`), SkeletalMesh(의상), Body(애님 없음)다. GASP 동작을 입히려면 Body 에 `anim_class=ABP_GenericRetarget` 와 `component_tags=["RTG_UEFN_to_Metahuman_nrw"]`(또는 `_ovw`)를 함께 넣는다. 첫 태그가 리타기터 이름이다. 여성 체형도 `_nrw` 로 손발 뼈가 마네킹을 따라온다(발 0.2 cm, 손은 체형 차이만큼).
- GASP 스트레이프 모드에서 시선을 돌리면 액터 yaw 는 바로 바뀌지만 보이는 몸은 루트 뼈 오프셋으로 예전 방향을 본다. 몸 방향은 메시 `root` 뼈 회전의 +Y(right vector)로 구한다. 뒤로 걸어도 몸은 돌지 않는다.

## 7. 셸

- zsh 는 변수 안의 공백으로 명령을 나누지 않는다. `M="ue run"; $M pie.state` 는 실패한다. 명령을 그대로 쓰거나 함수로 만든다.
- 오래 걸리는 명령을 파이프로 `tail` 에 넘기면 끝날 때까지 출력이 보이지 않고 앞쪽 요약이 잘린다. 결과는 파일로 받고 필요한 줄만 읽는다.
- Python 의 `os.kill(pid, 0)` 은 POSIX 에서는 생존 확인이지만 Windows 에서는 프로세스를 종료한다. 프로세스 확인은 커맨드라인으로 한다(맥: `ps -ww -o command= -p <pid>`). 오래된 기록의 pid 는 다른 프로세스가 다시 쓸 수 있으니 종료 전에 커맨드라인을 확인한다.
