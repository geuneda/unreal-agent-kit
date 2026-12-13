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
- 에디터 메모리: 한 세션에서 MetaHuman 의상 약 50개 임포트, PIE, MetaHuman 조립 여러 번을 재시작 없이 이어 하자 점유가 140 GB(맥 RAM 48 GB)까지 올라 OS 가 내려갔다. 불러온 에셋과 조립 데이터가 세션에 남고 `unreal.SystemLibrary.collect_garbage()` 는 거의 돌려주지 않는다(조립 1회 11.5 → 20.5 GB, GC 뒤 19 GB). `ue editor` 는 감시 프로세스를 같이 띄워 에디터의 physical footprint(Activity Monitor 의 "메모리", `proc_pid_rusage` 의 `ri_phys_footprint`)가 `UE_EDITOR_MEMORY_GB`(기본 RAM 절반)를 넘으면 SIGTERM, 30초 뒤에도 살아 있으면 SIGKILL 로 끈다. 기록과 프로세스별 최고 점유는 `Saved/Agent/memory-watchdog.log` 다. `ps` 의 RSS 는 압축·스왑된 메모리를 빼서 메모리 압박 때 작게 나오므로 판정에 쓰지 않는다. 무거운 일괄 작업은 항목마다 `ue stop`, `ue editor`(약 80초)로 다시 시작한다. 감시는 새 에디터의 pid 를 안 즉시(MCP 준비 전) 붙는다. `ue editor` 는 감시 상태 파일(`Saved/Agent/memory-watchdog-<pid>.json`)과 잠금으로 붙었는지 확인한다. 감시는 샘플이 성공하는 동안 10초마다 상태 파일의 `sampled` 를 갱신하고, 30초 넘게 갱신이 없으면 감시되지 않는 것으로 본다(조회가 막히거나 종료 대기 중일 때). 로그 쓰기는 별도 스레드라 로그 디스크가 막혀도 샘플링과 종료는 계속된다. 시작 시각을 끝내 못 읽은 새 에디터는 실행 마커를 `ps` 로 확인하며 닫고, `ps` 가 실패하면 신호를 보내지 않는다.
- 맵이 필요 없는 일괄 작업은 `ue editor "-ini:EditorPerProjectUserSettings:[/Script/UnrealEd.EditorLoadingSavingSettings]:LoadLevelAtStartup=None"` 로 띄운다. 시작 레벨을 열지 않아 시작 점유가 줄고(GASP 기반 맵에서 11.5 → 6.0 GB) 시작도 빨라진다. 엔진 커맨드라인의 맵 경로 인자는 AgentMode 에디터에서 먹히지 않았다.
- MetaHuman 조립 뒤 다음 MCP 호출 순간에 에디터가 SIGSEGV 로 죽을 때가 있다(3회 중 1회, 조립 결과는 이미 저장된 뒤). 크래시 처리에 약 2.5분이 걸리고 그동안 MCP 가 답하지 않아 `ue stop` 이 거부한다. `ue stop --force` 는 MCP 가 답하지 않을 때 `ue` 가 띄운 에디터(표시 인자, 실행 파일, 프로젝트로 찾고 시작 시각으로 같은 인스턴스인지 확인)만 SIGTERM, 30초 뒤 SIGKILL 로 끄고, 사라진 것까지 확인한다. 프로세스 판정에 pid 만 쓰면 재사용된 pid 에 신호를 보낼 수 있다. `proc_pid_rusage` 의 시작 시각(`ri_proc_start_abstime`)을 함께 본다.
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
- 에디터가 시작 직후나 임포트·조립 같은 긴 작업 중이면 도구가 "Not run: the Unreal Editor is running a slow task" 로 거부된다. 바뀐 것은 없다. `ue` 는 신원 확인과 도구 호출 모두 이 답이면 5초마다 다시 보내며 최대 15분 기다린다. 이 거부는 `isError: true` 로 온다. 같은 문구로 시작하는 정상 결과와 구분한다. 신원 확인에서 한 번 바쁨을 본 뒤의 요청 시간 초과도 바쁨으로 보고 기다리며, 기한까지 바쁘면 `ue stop` 은(`--force` 여도) 끄지 않는다.
- 모듈 캐시: 에디터 Python 은 한 번 import 한 패키지를 들고 있다. 패키지 위치를 옮기면 `importlib.reload` 가 "spec not found" 로 실패한다. 소스를 직접 실행하면 캐시 문제가 없다.
- MCP 메타 도구 `call_tool` 은 `toolset_name`, `tool_name`, `arguments` 로 나눠 받는다(`ue call call_tool '{"toolset_name":"SceneCaptureToolset.SceneCaptureToolset","tool_name":"ListModes","arguments":{"bIncludeUnavailable":false}}'`). 스키마의 필수 인자는 빼면 거부된다.
- Python 이 부른 엔진 함수 안에서 블루프린트 스크립트 경고가 나면 Python 에 RuntimeError 로 올라온다. 경고를 낸 블루프린트가 다른 에셋이어도 같다. 예: 컴포넌트에 애님 클래스만 넣고 `compile_blueprint` 를 부르면 미리보기 인스턴스의 애님 블루프린트가 빈 `ComponentTags[0]` 를 읽어 실패한다. 서로 기대는 값은 한 번에 넣고 컴파일한다.
- 블루프린트 컴포넌트 템플릿은 `SubobjectDataSubsystem.k2_gather_subobject_data_for_blueprint` 로 찾고 `SubobjectDataBlueprintFunctionLibrary.get_associated_object` 로 꺼낸다(`get_object` 는 폐기 예정). 템플릿 이름 끝에 `_GEN_VARIABLE` 이 붙는다.

- 에셋 임포트(FBX): 5.9 는 Interchange 가 기본이다. 레거시 `FbxImportUI` 를 쓰려면 `Interchange.FeatureFlags.Import.FBX 0` 을 켜고 끝나면 되돌린다. 애니메이션만 들이려고 `import_mesh=False`, `mesh_type_to_import=FBXIT_ANIMATION`, `original_import_type=FBXIT_ANIMATION`, `skeleton` 을 줘도 메시가 든 FBX 는 스켈레탈 메시·피직스 에셋과 `<이름>_Anim` 을 함께 만들었다. 남는 메시와 피직스 에셋을 지우고 `_Anim` 을 원래 이름으로 바꾼다. 텍스처를 품은 FBX 는 원본 옆에 `<파일>.fbm` 폴더를 푼다. 원본 폴더를 더럽히지 않으려면 FBX 를 작업 폴더로 복사해서 들인다.
- `AssetImportTask.save=True` 는 들인 메시만 저장하고 같이 만든 Skeleton 패키지는 저장하지 않았다. 에디터를 다시 띄우면 메시와 애니메이션이 골격을 잃는다("타깃 USkeleton 을 얻을 수 없습니다"). 첫 메시를 들인 뒤 `save_loaded_asset(mesh.skeleton)` 을 부른다. 깨진 메시 위에 다시 들이면 넘겨 준 골격을 무시하고 새 골격을 만들므로 폴더를 지우고 처음부터 들인다.
- 같은 세션에서 에셋 폴더를 지우고 같은 이름으로 다시 만들면 `create_asset` 이 None 을 돌려줄 때가 있다(지운 객체가 메모리에 남음). 에디터를 다시 띄우고 만든다.
- Python 에서 배열 원소 구조체를 바로 고치면 "temporary value" 오류가 난다. 배열을 `list()` 로 복사하고 원소를 꺼내 고친 뒤 다시 넣고 배열을 통째로 설정한다(`SkeletalMesh.materials` 등). `DataAssetFactory` 는 `data_asset_class` 를 줘야 원하는 데이터 에셋을 만든다. 재질 함수 핀 이름은 `get_material_function_inputs/outputs` 결과의 `get_editor_property("name")` 이다.

## 3. PIE, 네트워크, 입력

- 전용 서버 PIE: `LevelEditorPlaySettings` 의 `play_net_mode=PIE_CLIENT`, `play_number_of_clients`, `run_under_one_process=True`. 서버는 숨은 월드 `UEDPIE_0`, 클라이언트는 `UEDPIE_1..N` 이다.
- PIE 시작 직후에는 일부 폰의 PlayerState 가 아직 복제되지 않아 `player_id` 가 None 이다. 모든 월드에서 플레이어 수만큼 PlayerState 가 붙은 폰이 보일 때까지 기다린다.
- 클라이언트 월드에 SpectatorPawn 이 남는다. 폰 목록에서 뺀다.
- 시뮬레이티드 프록시는 보간 중이라 움직이는 동안 서버와 위치가 다르다. 입력을 멈추고 1초쯤 뒤에 비교한다.
- `InputToolset.ApplyInput`: 항목마다 액션(`refPath`)이나 키(`keyName`)와 0 이 아닌 값을 준다. `durationSeconds` 동안 누르고 뗀 뒤 끝난다. 다른 프로세스의 PIE 클라이언트에는 닿지 않는다(`run_under_one_process`). 화면 밖 PIE 에서 WidgetExecutor 키 입력은 게임 입력까지 가지 않았다.
- MCP 는 동시 호출을 받는다. 입력을 누른 채 상태를 읽으려면 입력 호출을 백그라운드로 두고 읽기 호출을 따로 보낸다.
- 같은 에디터에서 PIE 를 다시 시작하면 PlayerId 가 이어서 늘어난다(256, 257 다음 실행은 258, 259). PlayerId 로 고르는 값은 실행마다 달라진다. 검증은 `pie.state` 의 실제 값으로 한다.
- 뼈 좌표: `does_socket_exist`, `get_socket_location`, `get_bone_transform(이름)` 은 모두 같은 이름의 소켓을 먼저 찾는다(`GetBoneTransform` 이 `GetSocketTransform` 을 부른다). 컴포넌트의 런타임 소켓 오버라이드도 먼저 적용된다. 뼈만 읽으려면 `transform_from_bone_space(이름, Vector(), Rotator())` 를 쓴다. 뼈 인덱스로 계산하고 리더 포즈를 따른다. 리더에 없는 뼈는 원점이 나온다. `pie.bones` 는 이때 `location: null` 과 이유를 준다.

- 비신뢰 RPC 는 연결이 포화되면(`IsNetReady` 거짓) 경고 없이 버려진다(`NetDriver.cpp`). 연결의 틱당 허용량은 `CurrentNetSpeed x (1 / NetServerMaxTickRate)` 라서 기본 100 KB/s 면 30 Hz 서버에서 틱당 약 3.3 KB 다. 한 틱에 그보다 많이 몰아 보내면 뒤 RPC 가 사라진다. 송신량을 게임이 직접 예산으로 정한다면 `[/Script/OnlineSubsystemUtils.IpNetDriver] MaxClientRate`, `MaxInternetClientRate` 와 `[/Script/Engine.Player] ConfiguredInternetSpeed`, `ConfiguredLanSpeed` 를 올린다. 서버가 센 송신량과 클라이언트가 받은 양을 따로 세어 비교하면 바로 드러난다.
- 동적 서브오브젝트(런타임에 붙인 복제 컴포넌트)의 Client RPC 는 클라이언트에 컴포넌트가 생긴 뒤 보낸다. 클라이언트 쪽 `BeginPlay` 에서 Server RPC 로 준비를 알리게 하면 순서가 맞는다.
- `ue game` 은 엔진 인자를 앞에 두므로 접속 URL(`127.0.0.1`)을 첫 인자로 줄 수 없다. 클라이언트 접속 측정은 에디터 바이너리를 직접 `<uproject> 127.0.0.1 -game -AgentMode ...` 로 띄운다. 전용 서버는 `<uproject> <맵> -server -nullrhi -saveddirsuffix=Server` 다(쿠킹 없이 된다).
- 전용 서버는 UDP 7777 을 다른 프로세스가 쓰면 경고 없이 7778 로 연다(`IpNetDriver listening on port 7778`). `127.0.0.1` 로 붙는 클라이언트는 7777 로 보내 20초 뒤 `Connection TIMED OUT`(받은 패킷 없음)으로 기본 맵에 돌아간다. 서버 로그의 실제 포트를 읽어 `127.0.0.1:<포트>` 로 붙고, 측정 스크립트는 클라이언트가 원하는 맵에 있는지 확인한다.

## 4. 캡처, 렌더, 성능

- AgentMode 가 아닌 화면 밖 캡처 한 장은 TSR 이력이 없어 디더 노이즈가 낀다. AgentMode 의 `Agent.Capture` 와 녹화는 깨끗하다.
- 콘솔 `Agent.Capture <이름>` 은 `Saved/Agent/<이름>.png` 와 `.json` 을 쓴다. 이름은 `[A-Za-z0-9_.-]` 만 쓴다. 어느 월드에서 실행해도 첫 게임 뷰포트(`GEngine->GameViewport`)만 찍는다. 두 클라이언트 캡처가 같은 그림으로 나와서 알았다.
- 다른 PIE 월드, 정해진 카메라는 `SceneCaptureToolset.Capture` 다(월드, 카메라 위치·회전·FOV, 모드 `FinalImage`). 에디터 Python 의 `call_tool` 결과 `image.data` 에 PNG 가 base64 로 온다(`pie.shot`). 시간 누적이 없어 그림자에 점 노이즈가 낀다. 외형 확인에는 충분하다.
- `-AgentPerf=<초>` 는 `Saved/Agent/<이름>.perf.json` 에 frame, game, render, gpu 의 avg, p50, p95, p99, max(ms)를 쓴다. `ue game` 이 끝나면 한 줄로 요약한다.
- 성능 실행 중 실제 마우스가 게임 시점을 돌린다. `DefaultViewportMouseCaptureMode=NoCapture` 를 ini 덮어쓰기로 준다(`ue game` 이 한다).
- 뷰포트 녹화는 `Saved/Recordings` 에 쌓이고 오래된 것부터 지워진다. 남길 영상은 옮긴다.
- 영상 한 장 요약: `ffmpeg -i <영상.mp4> -vf "fps=2,scale=480:-1,tile=4x3" -frames:v 1 <요약.png>`.

- `-AgentCapture` 의 화면은 월드가 시작되자마자(시간을 멈추고 비동기 작업을 기다린 뒤) 찍히고, `-AgentPerf` 구간은 그 뒤에 시작한다. 시간이 지난 장면은 이 캡처로 못 찍는다. PIE 에서 `pie.shot`(거리·높이·FOV 지정)을 쓴다.
- 움직이는 인스턴스 수백~수천 개(ISM, 스킨드 메시)가 Lumen 장면에 들어가면 GPU 가 크게 오른다(군중 1,000에서 13 → 78 ms). `ShowFlag` 로 숨겨도 장면에는 남아 비용이 그대로라서 헷갈린다. `r.DynamicGlobalIlluminationMethod 0` 실행과 비교해 확인하고, 군중 컴포넌트의 `SetAffectDistanceFieldLighting(false)`, `SetAffectDynamicIndirectLighting(false)`, `SetVisibleInRayTracing(false)` 를 둔다.
- AnimToTexture(실험): 데이터 에셋에 빈 텍스처 에셋을 미리 만들어 넣어야 굽는다(없으면 조용히 실패). 정적 메시 LOD0 에 축소 설정을 걸면 굽기 뒤 빌드에서 축소가 일어나 뼈 인덱스·가중치 UV 가 보간되고 정점이 가시처럼 늘어난다. 스켈레탈 메시 LOD 를 `regenerate_lod` 로 만들고 낮은 LOD 를 `convert_skeletal_mesh_to_static_mesh(mesh, path, lod)` 로 바꿔 `skeletal_lod_index` 를 맞춰 굽는다. 재질은 `MF_BoneAnimation`(재질 속성 입출력)을 쓰고 `update_material_instance_from_data_asset` 이 텍스처·UV 채널 스위치를 채운다. 인스턴스 커스텀 데이터 0, 1 이 Frame, PrevFrame 이다.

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
- 에디터 설정 Save on Compile 이 Always 나 On Success 면 엔진이 조립 중 생성 블루프린트를 컴파일하면서 저장한다. `BlueprintEditorSettings` 는 Python 에 노출되지 않는다. `find_object` 로 얻은 CDO 에서 C++ 이름(`SaveOnCompile`)으로 읽어도 enum 이 노출되지 않아 변환에 실패한다. ini 는 계층(사용자 `Config/UserEditorPerProjectUserSettings.ini` 포함)과 실행 중 변경 때문에 현재 값과 다를 수 있다. 콘솔 `GET BlueprintEditorSettings SaveOnCompile` 이 현재 CDO 값을 카테고리 없이 로그에 쓴다(`[시각][프레임]SoC_Never`). 그 줄을 MCP 로그 조회로 읽으면 늦게 반영돼 가끔 못 찾는다(일괄 조립 48개 중 1번). `REDIRECTTOFILE <Saved 아래 상대 경로> GET ...` 은 명령 출력을 그 파일에 쓰고 돌아오기 전에 플러시하므로, 조립 직전에 호출마다 새 파일 이름으로 받아 동기로 읽고 지운다. 에디터에서는 `SET` 명령이 막혀 있다("Set commands not allowed in the editor"). `build` 는 Never 가 아니면 시작하지 않는다.
- `build_meta_human` 에 이름(`name_override`)을 비우면 엔진은 캐릭터 에셋 이름을 쓴다(`BP_MHC_<이름>`). `build` 도 같은 이름으로 결과를 찾는다.
- `try_add_object_to_edit` 로 등록한 캐릭터는 끝나면 `remove_object_to_edit` 로 푼다. 등록은 편집 데이터와 얼굴 텍스처 합성 모델을 에디터에 붙잡아 둔다.
- `BlueprintEditorLibrary.compile_blueprint` 는 성공 여부(bool)를 돌려준다. 실패면 저장하지 않는다.
- MetaHumanCharacter 원본 에셋(`MHC_*`)은 하나에 115~120 MB 다. GitHub 파일 한도 100 MB 를 넘는다. git 에서 빼고, 필요하면 `from_preset` 으로 다시 만든다. 조립 결과(블루프린트와 메시)는 파일마다 50 MB 아래다. 조립 결과는 원본 에셋을 참조하지 않는다.
- 조립 결과는 플러그인 콘텐츠(`/MetaHumanCharacter/...`)와 Core Data 옵션 콘텐츠(그룸 텍스처, 기본 의상 머티리얼)를 참조한다. 모든 기기에 Core Data 가 있어야 한다.
- `build_meta_human` 의 `common_folder_path` 에 프로젝트 폴더를 주면 엔진 ControlRig 오류(`Face_ControlBoard_CtrlRig` 의 "Cannot break link ...")로 실패했다. 비워 둔다. 공용 폴더를 주면 엔진이 공용 에셋을 그 폴더에 복제하고 조립 결과가 복제본을 참조하므로, 캐릭터 폴더와 함께 그 폴더도 저장해야 한다. 키트 `build` 는 공용 폴더를 받지 않는다. 설정 줄 읽기는 `-NOLOGTIMES` 실행처럼 시각 접두사가 없는 줄도 받는다.
- 5.9 조립 결과의 컴포넌트는 Face(애님 `ABP_Face`), SkeletalMesh(의상), Body(애님 없음)다. GASP 동작을 입히려면 Body 에 `anim_class=ABP_GenericRetarget` 와 `component_tags=["RTG_UEFN_to_Metahuman_nrw"]`(또는 `_ovw`)를 함께 넣는다. 첫 태그가 리타기터 이름이다. 여성 체형도 `_nrw` 로 손발 뼈가 마네킹을 따라온다(발 0.2 cm, 손은 체형 차이만큼).
- 의상 팩(`.mhpkg`)은 `AssetImportTask`(automated, save)로 임포트한다. 결과는 의상 아이템 `WI_*`(MetaHumanWardrobeItem)와 Chaos 의상 에셋이다. 받은 의상 아이템은 모두 `Outfits` 칸(여러 개 선택)에 들어간다. 캐릭터 컬렉션의 칸은 Hair, Eyebrows, Beard, Mustache, Eyelashes, Peachfuzz, Outfits, Top Garment, Bottom Garment, SkeletalMesh, Character 다. `MetaHumanInstance` 에는 선택을 지우는 함수가 없다. `set_single_slot_selection(칸, MetaHumanPaletteItemKey())` 로 비운 뒤 `try_add_slot_selection` 으로 하나씩 더한다(`metahuman.dress`).
- 의상 임포트 직후 엔진이 `libUnrealEditor-Zen` 의 curl 에서 SIGABRT(pointer being freed was not allocated)로 죽은 일이 있다. 충돌 처리기가 멈춰 프로세스는 살아 있고 MCP 는 답하지 않아, 다음 `ue run` 이 MCP initialize 시간 제한(600초) 뒤에 끝났다. 로그 끝의 `=== Critical error: ===` 로 확인한다. 일괄 작업은 실패한 호출을 `ue stop --force --instance` 로 그 에디터를 끈 뒤 새 에디터에서 한 번 다시 시도한다.
- 일괄 작업이 `ue editor --new` 를 기다리는 동안 Ctrl-C 를 누르면 인스턴스를 받기 전이라 일괄 작업은 끌 대상을 모른다. `ue editor` 프로세스 안에서 정리하면 신호가 오는 틈(예외 처리에 들어가기 전, `subprocess.run` 이 풀리는 0.25초, 두 번째 Ctrl-C)과 늦게 뜨는 에디터를 다 막을 수 없었다. 그래서 실행 마커를 맡는 감시 프로세스(`uekit/launchguard.py`, 새 세션)가 `open` 을 `Popen` 으로 시작하자마자 파이프로 알린다. `ue editor` 는 `open` 이 끝나기를 기다리지 않고 바로 마커를 찾아 메모리 감시를 붙인다(`open` 이 멈춰도 감시가 늦지 않다). 보고가 30초 안에 안 오면 감시 프로세스를 죽이지 않고 맡긴 채 끝난다. 인계 없이 EOF 가 오면 감시 프로세스는 `open` 의 결과와 상관없이 정리한다: 아직 도는 `open` 을 멈추면서 바로 마커를 찾고, `open` 이 끝난 뒤부터 늦게 뜨는 에디터를 60초 더 찾는다. 감시 프로세스는 에디터를 프로세스 표(`ps`)의 실행 파일 경로(부모가 미리 풀어 넘김)와 실행 마커로만 찾고 `kill` 로만 끈다(엔진·프로젝트 볼륨이 멈춰도 정리가 막히지 않게). `ue editor` 는 메모리 감시를 확인하면 감시 프로세스에 알리고(일반 실행은 그때 인계), 에디터가 보인 뒤 30초 안에 그 알림이 없으면 감시 프로세스가 부모의 생사와 상관없이 에디터를 끈다(부모가 볼륨 I/O 에 멈춘 경우). 감시 확인과 인계는 감시 프로세스가 받았다고 답해야(5초) 성공으로 친다. 감시 프로세스는 정리를 시작하면 파이프를 닫으므로 늦은 알림은 실패가 되고, `--new` 는 준비 줄을 낸 뒤라도 0 이 아닌 코드로 끝난다(부르는 쪽은 그 인스턴스를 끈다). 인계받지 못한 에디터는 종료 유예 없이 끄고, 끈 뒤 로그를 쓰기 전에 프로젝트 잠금을 놓는다. 메모리 감시를 붙이지 못한 새 에디터도 `ue editor` 가 유예 없이 끈다. 인계를 받으면 감시 프로세스는 프로젝트 잠금을 바로 놓고, 멈춘 `open` 은 10초 안에 거둔다. 감시 프로세스는 프로젝트 잠금 fd 를 물려받아(flock 은 같은 열린 파일을 가진 모든 fd 가 닫혀야 풀린다), 인계 없이 끝난 실행을 정리하는 동안 다음 `ue editor` 가 새로 띄우지 못하게 한다. `ue editor` 가 메모리 감시를 붙이면(일반) 또는 준비 줄을 내면(`--new`) 파이프에 인계를 쓰고, 그 전에 어떤 이유로든(Ctrl-C, 오류, kill) 끝나면 파이프가 EOF 가 되어 감시 프로세스가 그 마커의 에디터를 60초까지 기다려 찾아 끄고 `Saved/Agent/launch-guard.log` 에 적는다. 부르는 쪽은 `ue editor --new` 가 끝날 때까지 SIGINT 를 미뤄 두고(핸들러가 표시만 한다), 종료 코드와 상관없이 출력의 준비 줄로 인스턴스를 기록한 뒤 중단을 이어간다. Python `subprocess.run` 은 Ctrl-C 뒤 0.25초만 기다리고 자식을 SIGKILL 하므로 미루지 않으면 자식이 인계를 끝내지 못한다.
- 의상 팩(`.mhpkg`)은 zip 이다. 임포터는 `FileList.json` 의 경로를 대상 폴더 아래에 그대로 둔다. 변형이 여럿인 팩은 변형마다 `<변형>/Manifest.json`, `<변형>/FileList.json` 이 있고 zip 안의 경로(`<변형>/WI_...`)와 임포트 결과 경로(`<대상>/WI_...`)가 다르다. 완료 판정은 zip 경로가 아니라 `FileList.json` 목록으로 한다.
- 임포터는 변형마다 `Manifest.json` 의 `dependentPackages[0]` 폴더를 원래 위치로 보고, 목록의 `.uasset` 마다 원래 경로 → `<대상>/<목록 경로>` 리다이렉트를 걸어 복사한 에셋을 다시 저장한다. `packageRedirects` 가 있는 팩은 그 항목의 원래 경로를 쓴다. 일부 팩은 MetaHuman 공용 에셋(`/Game/MetaHumans/Common/...` 의 스켈레톤, 컨트롤 릭)을 사본으로 품고 이 방식으로 참조를 사본으로 돌린다. 원래 경로가 프로젝트에 있으면 재저장이 실패해도 참조가 깨지지 않아 존재 검사로는 못 잡는다. 그래서 확인은 원래 경로 참조가 남았는지로 한다(`metahuman.verify_package`, 새 에디터 세션에서). 반대로 팩이 싣지 않은 에셋을 가리키는 팩도 있다(예: 셔츠 팩의 의상 에셋이 빠진 재질 변형을 소프트 참조로 가리킴, 엔진 AssetCheck 도 같은 것을 보고한다). 엔진은 목록의 경로만 바꾸므로 이것은 임포트 실패가 아니라 팩 결함이고, 다시 임포트해도 그대로라 재시도가 같은 이유로 실패한다. 소프트 참조라도 의상의 렌더 재질 경로처럼 실제로 쓰일 수 있어 종류만으로는 무해한지 알 수 없다. 그래서 확인은 기본으로 실패시키고, 결과를 화면에서 본 뒤 그 팩 판에 한해 그 경로만 허용한다. 팩 zip 에 디렉터리 항목이 있거나 변형 둘이 같은 대상 경로를 실어도 엔진은 복사를 끝낸 뒤에야 알리거나(미사용 항목 오류) 알리지 않으므로(같은 파일이라도 변형마다 자기 리다이렉트로 다시 저장해 나중 변형이 덮어씀) 에디터 밖에서 먼저 거른다. 누락 참조는 `/Game` 만이 아니라 엔진·플러그인 마운트도 본다(`/Script/` 는 파일이 없는 네이티브 패키지라 뺀다). 존재 판정은 레지스트리 `get_assets_by_package_name` 으로 패키지 단위로 한다. `EditorAssetLibrary.does_asset_exist` 는 객체를 찾으므로 패키지 이름만 주면 마지막 조각을 객체 이름으로 붙여, 객체 이름이 다른 패키지를 없다고 본다. 엔진은 `FileList.json` 경로를 `NormalizeFilename`·`CollapseRelativeDirectories` 로 정규화한 뒤 zip 에서 찾으므로, 엔진 zip 리더는 압축 해제 크기가 2^31-1 바이트를 넘는 멤버를 읽지 않으므로(다른 파일은 계속 복사한다) 그런 멤버도 먼저 거부한다. 0바이트 멤버는 읽기 성공으로 돌려줘 빈 파일을 대상에 쓰고 임포터는 목록의 모든 파일을 복사하므로, 목록의 빈 파일도 먼저 거부한다. 목록 파일 하나가 다른 목록 파일을 폴더로 쓰면 디스크에 둘 다 만들 수 없는데 엔진은 다른 파일을 계속 덮어쓰므로 이것도 먼저 거부한다. 완료 확인은 `.uasset` 대응표만 보므로 목록은 `.uasset` 만 받는다(받은 무료 팩 49개, 파일 3520개가 모두 `.uasset` 이다). `.ubulk` 같은 부속 파일이 든 팩이 생기면 그때 확인 범위를 넓힌다. 사전 검사는 역슬래시·빈 조각·`.`·`..`·맨 앞 `~`(맥 `NormalizeFilename` 은 홈 경로로 펼쳐 절대 경로가 된다)가 없는 정규 경로만 받아(엔진은 복사할 때는 역슬래시를 바꾸지만 미사용 항목은 원래 `Entry.Path` 로 지워, 역슬래시 경로는 복사 뒤 미사용 오류가 난다) zip 대응·대상 경로·변형 겹침을 같은 표현으로 본다.
- 의상 색 바꾸기: Fab 무료 MetaHuman 의상 상당수(같은 제작자의 OA_ 계열 옷·신발)는 재질에 `diffuse_color_1`(몸판·가죽), `diffuse_color_2`(소매·덧단·바늘땀·끈) 같은 색 값이 있고 기본값이 회색·파랑이라 그대로 쓰면 여러 캐릭터가 같은 옷처럼 보인다. 이런 팩은 MetaHuman 인스턴스 파라미터(`get_instance_parameter_item_paths`)로는 아무것도 드러내지 않는다. 대신 조립이 캐릭터마다 만드는 `Clothing/MI_<WI>_<슬롯>` 인스턴스에 값을 넣으면 팩 원본을 건드리지 않고 캐릭터별 색이 된다(`metahuman.paint`). 무늬가 텍스처에 구워진 옷(체크 셔츠 등)은 색 값이 있어도 무늬가 안 바뀐다. 조립이 인스턴스를 만들지 않는 옷도 있다(팩 재질을 그대로 씀).
- 색을 고를 때는 PIE 대신 에디터 월드에 조립 블루프린트를 여러 개 세우고 `SceneCaptureToolset` `Capture`(월드 `refPath` 는 에디터 월드, `mode` BaseColor)로 한 장에 찍는다. 재질 값은 저장하지 않고 메모리에서만 바꿔 본다. 캐릭터 하나에 수 초라 PIE 보다 훨씬 빠르다. 에디터 월드는 애니메이션이 돌지 않아 손 보조 뼈를 쓰는 옷(소매가 긴 재킷 등)이 손에서 바닥으로 늘어나 보일 수 있다. PIE 에서는 정상이다.
- 조립 결과는 의상 팩의 텍스처와 머티리얼을 그대로 참조한다. 임포트 폴더를 지우거나 옮기면 안 된다. 의상 4~5개인 캐릭터 하나가 4K~8K 의상 텍스처 약 600 MB 를 끌어온다.
- 체형 복사: `get_body_constraints` 는 캐릭터를 편집 등록(`try_add_object_to_edit`)해야 값을 준다(아니면 빈 배열). 프리셋의 치수 제약은 모두 `is_active` false 라서 그대로 넣으면 체형이 바뀌지 않는다. 모두 활성으로 바꿔 `set_body_constraints` 뒤 `commit_body_state` 한다. 결과는 기준 프리셋과 정점마다 최대 약 5 cm 다르다. `compare_body_state` 의 허용 오차는 정점 거리(cm)이고 어긋난 정점마다 Error 를 로그에 남긴다(`metahuman.set_body`).
- 장갑: GASP 리타깃으로 움직이는 OPTIMIZED·MEDIUM 조립에서는 몸의 손 보조 뼈(`*_bulge_*`, `*_mcp_*`, `*_palm_*`, `*_metacarpal_slide_*` 등 140개)가 계산되지 않고 컴포넌트 원점에 있다. 몸 후처리 애님(`ABP_Body_PostProcess`)이 돌아도 같고 LOD 를 0 으로 고정해도 같다. 이 뼈에 가중치가 있는 의상(장갑)은 손에서 바닥 가운데로 늘어난다. 손을 덮는 의상을 빼거나 손가락 뼈로 가중치를 옮긴다. 뼈 위치는 `transform_from_bone_space` 로 원점 근처 뼈를 찾아 확인한다.
- GASP 스트레이프 모드에서 시선을 돌리면 액터 yaw 는 바로 바뀌지만 보이는 몸은 루트 뼈 오프셋으로 예전 방향을 본다. 몸 방향은 메시 `root` 뼈 회전의 +Y(right vector)로 구한다. 뒤로 걸어도 몸은 돌지 않는다.

## 7. 셸

- zsh 는 변수 안의 공백으로 명령을 나누지 않는다. `M="ue run"; $M pie.state` 는 실패한다. 명령을 그대로 쓰거나 함수로 만든다.
- 오래 걸리는 명령을 파이프로 `tail` 에 넘기면 끝날 때까지 출력이 보이지 않고 앞쪽 요약이 잘린다. 결과는 파일로 받고 필요한 줄만 읽는다.
- Python 의 `os.kill(pid, 0)` 은 POSIX 에서는 생존 확인이지만 Windows 에서는 프로세스를 종료한다. 프로세스 확인은 커맨드라인으로 한다(맥: `ps -ww -o command= -p <pid>`). 오래된 기록의 pid 는 다른 프로세스가 다시 쓸 수 있으니 종료 전에 커맨드라인을 확인한다.
