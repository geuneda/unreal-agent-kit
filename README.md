# unreal-agent-kit

코딩 에이전트가 언리얼 엔진 5.9 프로젝트를 창 없이 빌드·실행·검증하는 도구와 스킬이다.

- `ue` CLI: 빌드, 헤드리스 에디터(AgentMode) 시작·종료, 단독 게임과 성능 요약, 로그 요약, 에디터 MCP 호출
- `ueagent`: 에디터 안에서 도는 도우미. PIE 멀티플레이 시작, 창 포커스 없는 입력, 월드별 좌표 비교, 캡처·녹화, 블루프린트 기본값 수정
- Claude Code 스킬: [SKILL.md](SKILL.md). 작업 분야별 사용법과 함정은 `references/`, 키트 내부 설명은 `internals/`

표준 라이브러리만 쓴다(Python 3.10 이상). 지금은 macOS 에서 검증했다. Windows 는 빌드·게임 경로만 들어 있고 `ue editor` 는 아직 macOS 전용이다.

## 설치

```bash
git clone https://github.com/geuneda/unreal-agent-kit.git ~/Documents/GitHub/unreal-agent-kit
ln -s ~/Documents/GitHub/unreal-agent-kit/scripts/ue ~/.local/bin/ue
ln -s ~/Documents/GitHub/unreal-agent-kit ~/.claude/skills/unreal-agent-kit
```

`~/.local/bin` 이 PATH 에 있어야 한다.

키트를 고칠 기기는 문서 예산 검사를 커밋 훅으로 켠다.

```bash
git -C ~/Documents/GitHub/unreal-agent-kit config core.hooksPath .githooks
```

## 프로젝트 조건

- `.uproject` 에 `EditorToolset`, `SceneCaptureToolset` 플러그인을 켠다. Model Context Protocol 은 엔진 기본으로 켜진다.
- MCP 포트: `Config/DefaultEditorPerProjectUserSettings.ini`. 없으면 8000 이다. Launcher 로 연 다른 에디터가 8000 을 쓰므로 프로젝트마다 다른 값을 쓴다.

```ini
[/Script/ModelContextProtocol.ModelContextProtocolSettings]
ServerPortNumber=8010
```

- Claude Code 가 에디터 MCP 에 직접 붙는 `.mcp.json` 을 쓰면 같은 포트를 넣는다.
- 엔진 위치: `UE_ROOT` 환경 변수, 없으면 `.uproject` 의 EngineAssociation 으로 `/Users/Shared/Epic Games/UE_<판>`, `/Volumes/*/Epic Games/UE_<판>` 을 찾는다.

## 사용

프로젝트 폴더에서 실행한다.

```bash
ue build
ue editor
ue run pie.start '{"clients":2}'
ue run pie.press '{"action":"IA_Move","value":[0,1],"seconds":3,"world":2}'
ue run pie.sync
ue run pie.stop
ue stop
ue game -ResX=1920 -ResY=1080 -AgentCapture=perf -AgentPerf=20 -AgentCaptureExit -ExitTimeout=300
ue log game
```

전체 명령은 `ue --help`, 검증 흐름은 [SKILL.md](SKILL.md).

## 구조

```
SKILL.md                            스킬 진입점: 명령, 검증 원칙, 작업별 문서 색인, 관리 규칙
references/                         작업 분야별 사용법과 함정
internals/                          키트 코드를 고칠 때 읽는 내부 설명
scripts/ue                          CLI 진입점
scripts/uekit/                      CLI 구현(프로젝트·엔진 찾기, 에디터 시작, MCP 클라이언트)
scripts/ueagent/                    에디터 안 도우미(ue run 이 소스를 보내 실행)
scripts/doccheck.py                 스테이징된 문서의 예산·링크 검사(.githooks/pre-commit 이 부른다)
```
