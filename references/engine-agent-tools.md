# 엔진 내장 에이전트 도구 (UE 5.9)

엔진이 에이전트용 도구를 같이 준다. 같은 일을 직접 만들기 전에 여기부터 본다.

## Engine/Extras/AgentTools

| 파일 | 하는 일 |
|---|---|
| `ue_log_digest.py <로그> [--baseline <정상 로그>] [--json]` | 로그의 서로 다른 오류·경고를 개수와 첫 줄 번호로 묶고, 많이 찍힌 카테고리, 마커, 종료 이유를 보인다. `ue log` 가 부른다 |
| `ue_crash_triage.py <Saved/Crashes 폴더>` | 크래시·ensure 를 호출 스택 서명으로 묶는다 |
| `ue_trace_top.py <파일.utrace>` | 트레이스의 CPU 스코프를 시간순으로 보인다. TraceQuery 프로그램이 필요하다 |
| `ue_instances.py list` | 실행 중인 엔진 프로세스 기록을 읽는다. 맥에서는 `LOCALAPPDATA="$HOME/Library/Application Support/Epic"` 를 준다 |
| `uc_client.py` | Unreal Console 호스트(데몬, MCP)를 띄우고 부른다. UnrealConsoleRuntime 플러그인이 필요하다 |
| `run/native_run.py` | 패키지 게임 한 번 실행을 result.json 으로 정리한다(주로 Windows) |
| `look/compare.py` | 이미지 두 벌을 지각 지표로 비교한다(numpy, Pillow 필요) |
| `Skills/unreal-headless-run` | 무인 실행 규칙: 프로세스 선택, 감시 시간, 결과 읽기 |
| `Skills/unreal-log-triage` | 로그에서 진짜 원인을 찾는 순서 |
| `Skills/unreal-build-diagnosis` | 빌드 실패 진단, 가장 싼 확인부터 |

엔진 문서의 명령은 Windows 기준이다. 맥에서는 `Engine/Build/BatchFiles/Mac/Build.sh`, `Engine/Binaries/Mac/UnrealEditor-Cmd`, `UnrealEditor.app/Contents/MacOS/UnrealEditor` 를 쓴다.

## 무인 실행 규칙 (unreal-headless-run 요약)

- 모든 무인 실행에 `-AgentMode` 를 붙인다. 대화상자를 기본값으로 닫고, 크래시를 종료 코드로 바꾸고, result.json 을 쓴다.
- 감시 시간: `-ExitTimeout=<초>`(종료 124), `-NoProgressTimeout=<초>`(로그가 멈추면 125), `-HangTimeout=<초>`(게임 스레드 멈춤 126, 에이전트 모드 기본 300초, 에디터 900초).
- 게임 실행을 정해진 시간 뒤 끝내려면 `-Seconds=<N>` 이나 `-ExecCmds="<명령>; Quit"` 을 쓴다.
- 에디터 Python 한 번 실행: `UnrealEditor-Cmd <프로젝트> -AgentMode -run=pythonscript -script=<파일.py>`. 스크립트가 예외를 내면 -1 로 끝난다.
- 종료 코드: 0 정상, 1 오류, 3 치명 오류·크래시, 124 시간 초과, 125 진행 없음, 126 멈춤, 130 강제 종료.
- result.json: `exit_code`, `reason`(ok, exit_request, fatal, timeout, no_progress, hang), 카테고리별 오류·경고 수, `suppressed_dialogs`(답 없이 닫힌 질문), `fatal_message`. 엔진 종료 때 써서 종료 중 크래시는 빠진다. 종료 코드와 다르면 종료 코드를 믿는다.
- 같은 프로젝트를 두 프로세스가 동시에 쓰면 `Saved/` 와 Zen 데이터가 겹친다. 동시 실행마다 `-ZenDataPath=` 와 `-abslog=` 를 따로 준다.
- 맵이 떴다는 표시는 로그의 `LogLoad: Took ... to LoadMap(...)` 줄이다.

## 빌드 확인 (unreal-build-diagnosis 요약)

| 바꾼 것 | 가장 싼 확인 |
|---|---|
| `.Build.cs`, `.Target.cs`, `.uproject` 플러그인 | `Build.sh <타깃> Mac Development -Project=<프로젝트> -Mode=JsonExport -OutputFile=<json>` |
| `.cpp` 하나 | `clangd --check=<파일>`(compile_commands.json 필요), 또는 `Build.sh ... -SingleFile=<파일>` |
| 모듈 하나 | `Build.sh ... -Module=<모듈> -NoLink` |
| 전체 | `ue build` |

- `'X.h' file not found` 는 X.h 를 가진 모듈이 Build.cs 의존성에 없다는 뜻이다.
- UHT 오류가 나면 컴파일 전에 멈춘다. 고치면 두 번째 오류 묶음이 나올 수 있다.

## 에디터 MCP 의 쓸 만한 툴셋

`ue call list_toolsets '{}'` 로 전체를 본다. 이 키트가 쓰거나 써 볼 만한 것:

| 툴셋 | 용도 |
|---|---|
| `InputToolset.InputToolset` | `ApplyInput`: PIE·단독 게임에 키나 Enhanced Input 액션을 창 포커스 없이 넣는다 |
| `EditorToolset.EditorAppToolset` | `StartPIE`, `StopPIE`, `IsPIERunning` |
| `SceneCaptureToolset.SceneCaptureToolset` | 뷰포트 녹화(MP4), 월드 목록, 에디터 화면 캡처 |
| `MediaToolset.MediaToolset` | 이미지 읽기, 영상 프레임 샘플링 |
| `RewindDebuggerToolset.RewindDebuggerToolset` | Rewind Debugger 녹화의 객체·이벤트·프로퍼티 스냅샷 조회(시간에 따른 좌표 확인) |
| `BlueprintToolsets.BlueprintToolset`, `BlueprintDslToolset` | 블루프린트 변수, 부모, 컴포넌트 조회, 그래프를 텍스트로 읽기 |
| `Engine.LogSubsystem` | `GetLogEntries`: 실행 중 에디터의 로그를 카테고리로 읽기 |
| `ToolsetRegistry.AgentSkillToolset` | 엔진·플러그인·프로젝트(`<프로젝트>/Skills/`)의 Markdown 스킬 목록과 본문 |
| `MetaHumanGenerator` | MetaHuman 생성·편집(Core Data 옵션 콘텐츠 필요) |
| `WidgetFinder`, `WidgetExecutor` | Slate 위젯 찾기와 조작(에디터 UI). 게임 입력에는 InputToolset 을 쓴다 |
