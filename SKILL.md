---
name: unreal-agent-kit
description: 언리얼 엔진 5.9 프로젝트를 화면 없이 빌드·실행·검증할 때 쓴다. 헤드리스 에디터(AgentMode) 시작·종료, 에디터 MCP·Python 호출, PIE 멀티플레이 검증(좌표·상태값), 창 포커스 없는 입력, 캡처·녹화, 성능 측정, 블루프린트 기본값 수정, 로그 요약을 `ue` CLI 로 한다. 언리얼 C++·블루프린트·에셋·맵을 바꾸거나 실행해서 확인할 때 사용자가 말하지 않아도 먼저 불러 LESSONS.md 의 함정을 확인하고, 작업 뒤 새 교훈과 도구 개선을 이 저장소에 반영한다.
---

# Unreal Agent Kit

언리얼 5.9 프로젝트를 창을 띄우지 않고 다룬다. 도구는 두 부분이다.

- `scripts/ue`: 터미널에서 쓰는 CLI. 빌드, 에디터 시작·종료, 단독 게임, 로그 요약, MCP 호출을 한다.
- `scripts/ueagent/`: 에디터 안에서 도는 도우미. `ue run <모듈.함수>` 가 소스를 에디터로 보내 실행한다.

작업 전에 [LESSONS.md](LESSONS.md)에서 해당 분야 항목을 읽는다.

## 준비

1. `command -v ue` 로 설치를 확인한다. 없으면 [README.md](README.md)의 설치 절을 따른다.
2. 프로젝트 폴더나 그 하위 폴더에서 실행한다. 다른 곳에서는 `UE_PROJECT=<.uproject 경로>` 를 준다.
3. 엔진은 `UE_ROOT` 가 없으면 `.uproject` 의 EngineAssociation 으로 기본 설치 위치를 찾는다.
4. 프로젝트 조건: `.uproject` 에 EditorToolset, SceneCaptureToolset 플러그인을 켠다(ModelContextProtocol 은 엔진 기본). MCP 포트는 `Config/DefaultEditorPerProjectUserSettings.ini` 의 `ServerPortNumber` 다(없으면 8000). Launcher 로 연 다른 에디터와 겹치지 않는 값을 쓰고, `.mcp.json` 에도 같은 포트를 넣는다.

## 명령

| 할 일 | 명령 |
|---|---|
| 에디터 모듈 빌드 | `ue build` |
| C++ 진단(빌드 없이) | `ue compdb` 한 번, 그 뒤 `clangd --check=<파일.cpp>`(파일당 약 2초) |
| 에디터 시작·종료 | `ue editor [--new] [엔진 인자]`(메모리 감시 포함, 인자는 새로 띄울 때만, `--new` 는 떠 있는 에디터를 재사용하지 않고 멈춤. 출력에 `pid N, start S`. 새로 띄울 때는 실행 마커와 프로젝트 잠금을 맡는 감시 프로세스가 `open` 을 실행하고, `ue editor` 가 메모리 감시를 붙이기 전에, `--new` 면 이 줄을 내기 전에 어떤 이유로든 끝나거나, 에디터가 보인 뒤 30초 안에 메모리 감시가 확인되지 않으면 그 프로세스가 마커의 에디터를 프로세스 표로 찾아(늦게 뜨는 것도 60초 기다려) 끈다), `ue stop`, `ue stop --force`(답하지 않는 키트 에디터 종료), `ue stop --force --instance N:S`(그 인스턴스에만 신호, 키트가 이 프로젝트에 띄운 프로세스인지 확인). 모두 `ue editor` 가 띄운 에디터만 끈다. `ue run/py/call --instance N:S ...` 는 MCP 에 답한 에디터가 그 인스턴스일 때만 보낸다 |
| 로그 요약 | `ue log`, `ue log game`, `--baseline <정상 실행 로그>` |
| 단독 게임·성능 | `ue game -ResX=1920 -ResY=1080 '-ExecCmds=scalability 2' -AgentCapture=<이름> -AgentPerf=20 -AgentCaptureExit -ExitTimeout=300` |
| 커맨드렛 | `ue cmd -run=<이름> <인자>` |
| 에디터 Python | `ue py <파일.py>` |
| 도우미 함수 | `ue run <모듈.함수> '<json>'` |
| MCP 도구 | `ue tools`, `ue call <도구> '<json>'` |

`ue editor` 는 메모리 감시를 같이 띄운다. 에디터 점유가 `UE_EDITOR_MEMORY_GB`(기본 RAM 절반)를 넘으면 에디터를 끈다. 기록은 `Saved/Agent/memory-watchdog.log` 다. 임포트·조립 같은 무거운 일괄 작업은 항목마다 에디터를 다시 시작하고, 맵이 필요 없으면 시작 레벨 없이 띄운다(LESSONS.md 1절).

## 검증 원칙

1. 동작은 좌표와 상태값으로 확인한다. 스크린샷은 외형, UI, 애니메이션 품질을 볼 때만 쓴다.
2. 입력은 엔진 `InputToolset.ApplyInput`(`pie.press`)으로 넣는다. 창 포커스가 필요 없다. OS 키 입력과 WidgetExecutor 키 입력은 PIE 게임 입력에 닿지 않는다.
3. 실행마다 종료 코드, result.json 의 `reason`, 로그 요약을 본다. 종료 코드 0 만으로 성공이라고 하지 않는다.
4. 영상은 녹화한 뒤 ffmpeg 로 한 장짜리 요약 이미지를 만들어 본다(LESSONS.md 캡처 절).

## PIE 멀티플레이 검증

```bash
ue editor
ue run pie.start '{"clients":2}'
ue run pie.press '{"action":"IA_Move","value":[0,1],"seconds":3,"world":2}'
ue run pie.sync
ue run pie.props '{"names":"<프로퍼티>","world":0}'
ue run pie.stop
```

- `world` 는 PIE 인스턴스 번호다. 전용 서버가 0, 클라이언트가 1..N 이다.
- `pie.start` 는 모든 월드에 플레이어 수만큼 PlayerState 가 붙은 폰이 보일 때 끝난다.
- `pie.press` 는 월드별 이동 거리(`moved_cm`)를 돌려준다. 누르는 동안 상태를 보려면 `press` 를 백그라운드로 돌리고 `props` 를 따로 부른다. MCP 는 동시 호출을 받는다.
- `pie.sync` 는 정지 뒤 플레이어마다 서버 대비 최대 위치 차이(cm)를 준다.
- `pie.bones '{"bone":"hand_r","world":1}'` 는 폰과 자식 액터의 모든 스켈레탈 메시에서 그 뼈의 월드 좌표를 준다. 리타깃·부착이 따라오는지 좌표로 본다.
- 첫 클라이언트 화면은 `pie.capture '{"name":"<이름>"}'` 이다. 엔진 `Agent.Capture` 는 `world` 와 상관없이 첫 PIE 뷰포트만 찍는다.
- 다른 월드나 정면 외형은 `pie.shot '{"name":"<이름>","player_id":256,"world":2,"angle":30}'` 이다. 재질 누락은 `"mode":"BaseColor"`(조명과 상관없는 알베도)로 본다. 역광이나 그림자에 묻히지 않고 엔진 기본 격자 재질이 그대로 드러난다. 보이는 몸(루트 뼈)이 향한 쪽에서 `angle` 만큼 돈 자리에 카메라를 두고 화면 밖에서 렌더한다. 영상은 `pie.record_start` 와 `pie.record_stop`.
- 그 밖의 함수와 인자는 `scripts/ueagent/` 의 파일을 읽는다.

## 블루프린트 기본값

`ue run assets.set_defaults '{"blueprint":"/Game/<경로>","values":{"<프로퍼티>":"/Game/<에셋>"}}'`

- modify, 값 설정, 컴파일, 저장까지 하고 읽은 값을 돌려준다.
- `/` 로 시작하는 문자열은 에셋으로 불러온다. 블루프린트 에셋은 생성 클래스로 바꾼다.
- 컴포넌트 값은 `assets.set_component_defaults '{"blueprint":"/Game/<경로>","component":"Body","values":{...}}'` 이다. 서로 기대는 값은 한 번에 넣는다. 컴파일은 값을 다 넣은 뒤 한 번 한다.

## MetaHuman 만들기

```bash
ue run metahuman.from_preset '{"preset":"/MetaHumanCharacter/Optional/Presets/<이름>","character":"/Game/<폴더>/MHC_<이름>"}'
ue run metahuman.build '{"character":"/Game/<폴더>/MHC_<이름>","folder":"/Game/<폴더>","name":"<이름>"}'
```

- 준비: 프로젝트에서 `MetaHumanCharacter`(MetaHuman Creator) 플러그인을 켜고 에디터를 다시 시작한다. 엔진 옵션 "MetaHuman Creator Core Data" 를 설치한다. 에디터가 MetaHuman 클라우드에 로그인돼 있어야 한다(LESSONS.md 6절).
- `from_preset` 은 복제, 클라우드 얼굴 리그, 텍스처 받기까지 한다(약 30~50초). 대상이 이미 있으면 멈춘다. 끊긴 작업을 이으려면 `"resume":true` 를 준다.
- `build` 는 블루프린트와 메시를 조립한다(약 30초). 텍스처가 덜 받아졌거나 에디터 설정 Save on Compile 이 Never 가 아니면 시작하지 않는다. 엔진이 MetaHuman 오류를 로그에 남기거나 생성 블루프린트가 컴파일되지 않으면 저장하지 않고 실패한다. `name` 을 빼면 캐릭터 에셋 이름을 쓴다.
- 의상과 체형:

```bash
ue run metahuman.import_package '{"file":"<.mhpkg 경로>","destination":"/Game/<폴더>/Outfits/<이름>"}'
ue run metahuman.set_body '{"character":"/Game/<폴더>/MHC_<이름>","reference":"/MetaHumanCharacter/Optional/Presets/<체형 기준>"}'
ue run metahuman.dress '{"character":"/Game/<폴더>/MHC_<이름>","slots":{"Outfits":["/Game/<폴더>/Outfits/<이름>/WI_<옷>"],"Hair":"/MetaHumanCharacter/Optional/Grooms/Bindings/Hair/WI_Hair_S_BuzzCut","Beard":""}}'
ue run metahuman.paint '{"blueprint":"/Game/<폴더>/<이름>/BP_<이름>","items":{"/Game/<폴더>/Outfits/<팩>/WI_<옷>":{"diffuse_color_1":"#1F2A44","WearMaskStrength":0.5}}}'
```

- `paint` 는 조립 결과 폴더의 `Clothing/MI_<WI 이름>_<슬롯>`(조립이 외형마다 만드는 재질 인스턴스, 부모는 팩 재질)에 값을 넣고 저장한다. `#RRGGBB`(sRGB)는 벡터, 숫자는 스칼라다. 모든 항목을 먼저 검사하고, 하나라도 없는 파라미터면 아무것도 쓰지 않는다. 다시 조립하면 인스턴스가 새로 생기므로 조립 뒤마다 다시 부른다.

- `import_package` 는 팩(zip) 안 `FileList.json`(변형이 여럿이면 변형 폴더마다 하나)에 적힌 `.uasset` 이 대상 폴더에 모두 있고, 레지스트리가 모두 알고, 엔진이 바꿨어야 할 원래 경로 참조가 없을 때만 건너뛴다(아니면 덮어써 다시 임포트한다). 변형 `Manifest.json` 의 `assetType` 이 `OutfitClothing`·`SkeletalClothing`·`Groom` 이 아니면 거부한다(없으면 엔진이 `CharacterAssembly` 로 보고 `/Game/MetaHumans` 로 들인다). 임포트 뒤에는 에셋과 옷 항목이 생겼는지만 본다. 엔진 임포터는 복사와 참조 재저장 실패를 돌려주지 않고, 같은 세션의 레지스트리는 저장 전 상태를 보여 줄 수 있다. 그래서 에디터를 다시 띄운 새 세션에서 `ue run metahuman.verify_package '{"file":"<.mhpkg>","destination":"<폴더>"}'` 로 같은 세 가지를 디스크 기준으로 확인하고, 팩에도 프로젝트(엔진·플러그인 콘텐츠 포함)에도 없는 패키지를 가리키는 참조(`/Script/` 네이티브 패키지 제외, 하드·소프트, 참조한 에셋과 함께 보고)도 실패로 본다. 이런 참조는 팩 결함이라 다시 임포트해도 그대로이므로 `import_package` 의 건너뛰기 판정에는 넣지 않는다. 결과를 화면에서 확인해 문제없다고 본 것만 `"allowed_missing":["<패키지 경로>"]` 로 넘기면 통과하고, 결과의 `allowed missing references` 에 남는다. `"wardrobe_items":["<팩 안 상대 경로>"]` 를 주면 그 경로가 `MetaHumanWardrobeItem` 인지도 본다. 팩 해석(변형 목록, `Manifest.json` 형식과 `assetType`, `FileList.json` 경로(엔진이 정규화해 찾고 미사용 항목은 원래 경로로 지우므로 역슬래시·빈 조각·`.`·`..`·맨 앞 `~` 없는 정규 형태의 `.uasset` 만, 부속 파일은 완료 확인이 보지 않으므로 거부)와 zip 멤버, 어느 목록도 쓰지 않는 멤버(디렉터리 항목 포함, 엔진은 복사한 뒤 오류로 보고한다), 엔진이 읽지 못하는 2^31-1 바이트 초과 멤버, 빈 파일(엔진은 목록의 모든 파일을 복사하고 0바이트를 그대로 써 기존 파일을 비운다), 변형끼리 같은 대상 경로를 쓰는지(변형마다 자기 리다이렉트로 다시 저장해 나중 변형이 덮어쓴다), 목록 파일을 다른 목록 파일이 폴더로 쓰는지, 원래 경로 대응표, CRC)은 `unreal` 없이 도는 `scripts/ueagent/mhpkg.py` 에 있어 에디터 밖 사전 검사에서도 그대로 불러 쓴다. `ue run` 은 대상 모듈이 `import <이름>` 줄로 부르는 같은 폴더 모듈을 함께 보낸다. `"force":true` 면 검사 없이 덮어써 임포트한다. `"expected":"<지문>"` 을 주면 팩 목록을 읽은 같은 열기에서 지문을 확인해 다르면 멈춘다(`verify_package` 도 같다). 엔진이 이번 작업에서 임포트한 객체(`imported_object_paths`)가 없으면 실패다(AssetTools 가 팩토리 전에 거부한 경우). 임포트 호출 동안 `LogMetaHumanSDK` 오류(복사 실패, Manifest·FileList 거부 등)나 누락 파일 경고, `LogSavePackage` 저장 실패가 새로 찍히면 실패다(엔진은 이것을 돌려주지 않고 리포트 로그로만 남긴다). 임포트가 중간에 끊긴 팩은 지우지 않고 `force` 로 다시 임포트한 뒤 새 세션의 `verify_package` 로 판정한다. `mhpkg.fingerprint` 는 zip 멤버 이름·CRC·크기로 팩 판을 구분한다. 확인이 원래 경로 참조와 의존성까지 보므로 남은 파일이 실패를 가리지 못한다. 덮어쓰기 전에 팩 CRC 를 확인한다(손상된 멤버가 멀쩡한 파일을 덮지 않게). `dress` 는 같은 칸에 이미 등록된 의상 키를 다시 쓴다. `.mhpkg` 는 TCC 보호 폴더(`~/Downloads` 등) 밖에 둔다. `dress` 의 칸 값이 목록이면 그 칸을 비우고 모두 입히고, 문자열이면 하나만 고르고, 빈 문자열이면 비운다. `set_body` 는 기준 프리셋의 치수를 복사한다.
- 저장 용량, 공용 폴더 오류, GASP 리타깃 설정, 장갑 문제는 LESSONS.md 6절을 본다.

## 더 볼 것

- 에디터 Python 규칙과 자주 쓰는 코드: [references/python-in-editor.md](references/python-in-editor.md)
- 엔진 내장 에이전트 도구(로그·크래시·트레이스 분석, 헤드리스 실행 규칙, 에디터 툴셋): [references/engine-agent-tools.md](references/engine-agent-tools.md)

## 이 스킬 개선

1. 작업 중 시간을 잃은 문제를 풀면 LESSONS.md 에 한 항목(증상, 원인, 해결)으로 적는다.
2. 같은 에디터 스크립트를 두 번 쓰면 `ueagent` 함수나 `ue` 명령으로 만든다.
3. 바꾼 뒤 이 저장소에 커밋하고 푸시한다.
4. 공개 저장소다. 회사·프로젝트 이름, 개인 경로, 계정 정보를 넣지 않는다. 프로젝트 고유 내용은 그 프로젝트 문서에 둔다.
