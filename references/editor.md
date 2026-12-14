# 에디터 실행과 제어

## 시작

- `ue editor` 는 `-AgentMode` 로 띄운다. 창 없이 화면 밖에서 렌더하고(`-RenderOffScreen`) 대화상자를 기본값으로 닫는다. 에디터를 직접 띄울 때도 붙인다. 창을 숨기거나 `open -j` 로 띄우면 PIE 렌더가 갱신되지 않는다. 캡처가 멈춘 화면이 되고 `CaptureGameViewport` 는 "no drawable area" 를 낸다.
- 엔진 인자는 새로 띄울 때만 들어간다. `--new` 는 떠 있는 에디터를 쓰지 않고 멈춘다. 출력의 `pid N, start S` 가 인스턴스 표시다. `ue run/py/call --instance N:S ...` 는 그 인스턴스에만 보낸다.
- macOS 개인정보 보호(TCC): 에디터가 `~/Documents`, `~/Desktop`, `~/Downloads` 의 파일을 읽으면 보이지 않는 동의 창을 기다리며 게임 스레드가 멈춘다. 에디터가 읽을 파일은 이 폴더 밖에 둔다.
- 맵이 필요 없는 일괄 작업은 `ue editor "-ini:EditorPerProjectUserSettings:[/Script/UnrealEd.EditorLoadingSavingSettings]:LoadLevelAtStartup=None"` 로 띄운다. 시작 점유가 줄고(11.5 → 6.0 GB) 시작이 빨라진다. 엔진 커맨드라인의 맵 경로 인자는 AgentMode 에디터에서 먹히지 않았다.
- 다른 프로젝트로 바꿀 때는 `ue stop` 뒤 대상 프로젝트에서 `ue editor` 를 실행한다. 에디터 안에서 바꾸면 인자와 로그가 섞인다.
- 커맨드렛은 `ue cmd` 로 돌린다. 일반 에디터와 자동 복구 기록, MCP 포트가 겹치지 않는다.
- 첫 실행은 셰이더와 DDC 때문에 몇 분 걸린다(대형 샘플 3분 이상). 샘플이 주는 DDC 팩(`DerivedDataCache/Compressed.ddp`)을 같이 복사하면 줄어든다.

## 종료

- `ue stop` 은 `ue editor` 가 띄웠고 MCP 로 신원이 확인된 에디터만 끈다.
- 답하지 않는 에디터는 `ue stop --force` 로 끈다. 여럿 떠 있으면 `--instance N:S` 로 하나만 끈다.
- 에디터가 시작 직후나 임포트·조립 같은 긴 작업 중이면 MCP 도구가 "Not run: the Unreal Editor is running a slow task" 로 거부된다. 바뀐 것은 없다. `ue` 가 5초마다 다시 보내며 15분까지 기다린다. 그동안 `ue stop` 은 `--force` 여도 끄지 않는다.

## 메모리

- 에디터는 불러온 에셋과 조립 데이터를 세션에 남긴다. `unreal.SystemLibrary.collect_garbage()` 는 거의 돌려주지 않는다. 의상 약 50개 임포트, PIE, MetaHuman 조립을 한 세션에서 이어 하자 140 GB(RAM 48 GB)까지 올라 OS 가 내려갔다.
- `ue editor` 는 메모리 감시를 같이 띄운다. 점유가 `UE_EDITOR_MEMORY_GB`(기본 RAM 절반)를 넘으면 에디터를 끈다. 기록은 `Saved/Agent/memory-watchdog.log` 다.
- 무거운 일괄 작업은 항목마다 `ue stop`, `ue editor`(약 80초)로 다시 시작한다.

## 로그

- 맥 위치: 에디터는 `~/Library/Logs/Unreal Engine/<프로젝트>Editor/`, `-game` 은 `~/Library/Logs/<프로젝트>/<프로젝트>.log`. result.json 은 같은 폴더의 `UnrealEditor-<pid>.result.json` 이다.
- `ue editor` 는 프로젝트별 로그 `<프로젝트>-agent-<해시>.log` 를 쓴다. `ue log` 는 떠 있는 키트 에디터의 로그를 요약한다.
- 에디터 시작 로그의 `LogAutomationTest: Condition failed` 14건(TextureGraph)은 엔진 잡음이다. 정상 실행 로그를 하나 남겨 `--baseline` 으로 거른다.

## 멈춤과 크래시

- 멈춘 것 같으면 `sample <pid> 2 -file <파일>` 로 GameThread 스택을 본다. 로그의 프레임 번호(`[ 238]` 자리)가 늘지 않으면 게임 스레드가 막힌 것이다.
- 크래시는 로그 끝의 `=== Critical error: ===` 로 확인한다. 충돌 처리에 몇 분 걸리거나 처리기가 멈추면 프로세스는 살아 있고 MCP 만 답하지 않는다. 다음 `ue run` 은 MCP 시간 제한(600초) 뒤에 끝난다.
- 그 에디터를 `ue stop --force --instance N:S` 로 끄고 새 에디터에서 한 번 다시 한다.
