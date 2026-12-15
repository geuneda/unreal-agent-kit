---
name: unreal-agent-kit
description: 언리얼 엔진 5.9 프로젝트를 화면 없이 빌드·실행·검증할 때 쓴다. `ue` CLI 로 헤드리스 에디터(AgentMode) 시작·종료, 에디터 MCP·Python 호출, PIE 멀티플레이 검증, 창 포커스 없는 입력, 캡처·녹화, 성능 측정, 블루프린트 기본값, MetaHuman 조립을 한다. 언리얼 C++·블루프린트·에셋·맵을 바꾸거나 실행해서 확인할 때 사용자가 말하지 않아도 먼저 불러 작업 분야 문서의 함정을 확인한다.
---

# Unreal Agent Kit

언리얼 5.9 프로젝트를 창을 띄우지 않고 다룬다. 도구는 두 부분이다.

- `scripts/ue`: 터미널 CLI. 빌드, 에디터 시작·종료, 단독 게임, 로그 요약, MCP 호출을 한다.
- `scripts/ueagent/`: 에디터 안 도우미. `ue run <모듈.함수>` 가 소스를 에디터로 보내 실행한다.

## 준비

1. `command -v ue` 로 설치를 확인한다. 없으면 [README.md](README.md) 의 설치 절을 따른다.
2. 프로젝트 폴더나 그 하위 폴더에서 실행한다. 다른 곳에서는 `UE_PROJECT=<.uproject 경로>` 를 준다.
3. 새 프로젝트는 README.md 의 프로젝트 조건 절(플러그인, MCP 포트, 엔진 위치)을 맞춘다.

## 명령

인자 전체는 `ue --help` 를 본다.

| 할 일 | 명령 |
|---|---|
| 에디터 모듈 빌드 | `ue build` |
| C++ 진단(빌드 없이) | `ue compdb` 한 번, 그 뒤 `clangd --check=<파일.cpp>`(파일당 약 2초) |
| 에디터 시작·종료 | `ue editor [--new] [엔진 인자]`, `ue stop [--force] [--instance N:S]` |
| 로그 요약 | `ue log`, `ue log game`, `--baseline <정상 실행 로그>` |
| 단독 게임·성능 | `ue game -ResX=1920 -ResY=1080 '-ExecCmds=scalability 2' -AgentCapture=<이름> -AgentPerf=20 -AgentCaptureExit -ExitTimeout=300` |
| 커맨드렛 | `ue cmd -run=<이름> <인자>` |
| 에디터 Python | `ue py <파일.py>` |
| 도우미 함수 | `ue run <모듈.함수> '<json>'` |
| MCP 도구 | `ue tools`, `ue call <도구> '<json>'` |

## 검증 원칙

1. 동작은 좌표와 상태값으로 확인한다. 스크린샷은 외형, UI, 애니메이션 품질을 볼 때만 쓴다.
2. 입력은 엔진 `InputToolset.ApplyInput`(`pie.press`)으로 넣는다. 창 포커스가 필요 없다.
3. 실행마다 종료 코드, result.json 의 `reason`, 로그 요약을 본다. 종료 코드 0 만으로 성공이라고 하지 않는다.
4. 오래 걸리는 명령은 출력을 파일로 받고 필요한 줄만 읽는다. `tail` 로 파이프하면 끝날 때까지 안 보이고 앞쪽 요약이 잘린다.

PIE 멀티플레이 검증의 기본 흐름:

```bash
ue editor
ue run pie.start '{"clients":2}'
ue run pie.press '{"action":"IA_Move","value":[0,1],"seconds":3,"world":2}'
ue run pie.sync
ue run pie.stop
```

## 작업별 문서

작업에 맞는 파일만 읽는다. 파일마다 사용법과 함정이 같이 있다.

| 작업 | 문서 |
|---|---|
| 에디터 시작·종료, 로그, 메모리, 멈춤·크래시 | [references/editor.md](references/editor.md) |
| 에디터 Python, MCP 도구, API 찾기, 도우미 추가 | [references/python-in-editor.md](references/python-in-editor.md) |
| 블루프린트 기본값, FBX 임포트, 에셋 만들기 | [references/assets.md](references/assets.md) |
| Fab 에셋 검색, 라이브러리 팩 받기 | [references/fab.md](references/fab.md) |
| PIE 멀티플레이, 입력, 뼈 좌표 | [references/pie.md](references/pie.md) |
| 전용 서버, 단독 클라이언트, 복제·RPC | [references/network.md](references/network.md) |
| 캡처, 녹화, 성능, 렌더 비용, AnimToTexture | [references/capture-perf.md](references/capture-perf.md) |
| 빌드, C++, clangd | [references/build.md](references/build.md) |
| MetaHuman 만들기, 조립, 체형 | [references/metahuman.md](references/metahuman.md) |
| MetaHuman 의상 임포트, 입히기, 색 | [references/metahuman-outfits.md](references/metahuman-outfits.md) |
| Game Animation Sample, MetaHuman 에 GASP 동작 | [references/gasp.md](references/gasp.md) |
| 엔진 내장 에이전트 도구, 무인 실행 규칙 | [references/engine-agent-tools.md](references/engine-agent-tools.md) |

키트 코드를 고칠 때만 읽는 내부 설명: 에디터 수명 [internals/editor.md](internals/editor.md), 메모리 감시·실행 감시 프로세스 [internals/editor-guards.md](internals/editor-guards.md), MetaHuman 조립 [internals/metahuman.md](internals/metahuman.md), 의상 팩 [internals/mhpkg.md](internals/mhpkg.md).

## 이 키트 고치기

새로 안 사실은 한 곳에만 쓴다. 쓰기 전에 `rg` 로 같은 내용을 찾아 그 항목을 고친다.

| 안 사실 | 둘 곳 |
|---|---|
| 같은 에디터 스크립트를 두 번 썼다 | `ueagent` 함수나 `ue` 명령으로 만든다 |
| 키트가 이제 처리하는 문제 | 사용 문서에서 지운다. 이유가 코드로 안 보이면 `internals/` 에 한두 문장 |
| 리뷰에서 나온 경계 사례 | 코드와 `internals/`. 사용 문서에는 쓰는 쪽이 알아야 할 동작만 |
| 엔진·플랫폼 함정, 명령 사용법 | 그 작업의 `references/` 파일. 맞는 파일이 없으면 새로 만들고 위 표에 한 줄 더한다 |
| 한 프로젝트에만 맞는 사실 | 그 프로젝트의 문서 |

- 항목은 `- <증상이나 상황>: <원인>. <해결>.` 형식으로 세 문장 안에 쓴다.
- 예산: SKILL.md 6000 바이트, 그 밖의 문서 파일 5000 바이트, 한 줄 600 바이트. 커밋 훅이 `scripts/doccheck.py` 로 커밋될 내용(스테이징된 파일)의 예산과 링크를 검사한다. 넘으면 이 순서로 줄인다: 키트가 처리하는 항목 지우기, 중복 합치기, 내부 설명을 `internals/` 로 옮기기, 파일 나누기.
- 바꾼 뒤 이 저장소에 커밋하고 푸시한다. 공개 저장소다. 회사·프로젝트 이름, 개인 경로, 계정 정보를 넣지 않는다.
