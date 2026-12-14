# MetaHuman 만들기

```bash
ue run metahuman.from_preset '{"preset":"/MetaHumanCharacter/Optional/Presets/<이름>","character":"/Game/<폴더>/MHC_<이름>"}'
ue run metahuman.build '{"character":"/Game/<폴더>/MHC_<이름>","folder":"/Game/<폴더>","name":"<이름>"}'
ue run metahuman.set_body '{"character":"/Game/<폴더>/MHC_<이름>","reference":"/MetaHumanCharacter/Optional/Presets/<체형 기준>"}'
```

의상은 [metahuman-outfits.md](metahuman-outfits.md), GASP 동작 입히기는 [gasp.md](gasp.md) 를 본다.

## 준비

- 프로젝트에서 `MetaHumanCharacter`(MetaHuman Creator) 플러그인을 켜고 에디터를 다시 시작한다.
- 엔진 옵션 콘텐츠 "MetaHuman Creator Core Data"(Launcher 의 엔진 옵션)를 설치한다. 없으면 로그에 `MetaHuman Optional Content folder not found` 가 찍힌다. 조립 결과도 Core Data 를 참조하므로 모든 기기에 있어야 한다.
- 얼굴 리그(`request_auto_rigging`)와 고해상도 텍스처(`request_texture_sources`)는 MetaHuman 클라우드 요청이다. Launcher 없이 띄운 에디터도 저장된 로그인을 쓴다. 상태는 `unreal.new_object(unreal.MetaHumanIdentity).is_logged_in_to_service()` 로 본다.
- 에디터 설정 Save on Compile 이 Always 나 On Success 면 엔진이 조립 중 생성 블루프린트를 컴파일하며 저장한다. 그래서 `build` 는 Never 일 때만 시작한다. 에디터에서는 `SET` 콘솔 명령이 막혀 있다.

## 명령

- `from_preset` 은 프리셋 복제, 클라우드 얼굴 리그, 텍스처 받기까지 한다(약 30~50초). 프리셋은 `/MetaHumanCharacter/Optional/Presets/` 에 29개 있다. 복제만 하면 조립이 "리깅되지 않음", "텍스처 없음"으로 거부된다.
- 대상이 이미 있으면 `from_preset` 은 멈춘다. 끊긴 작업은 `"resume":true` 로 빠진 단계만 잇는다. 리그를 다시 요청하면 얼굴 DNA(블렌드셰이프 포함)가 바뀌므로 `resume` 은 리그된 캐릭터를 다시 리깅하지 않는다.
- `build` 는 블루프린트와 메시를 조립한다(약 30초). 텍스처가 덜 받아졌으면 시작하지 않는다. 엔진이 MetaHuman 오류를 로그에 남기거나 생성 블루프린트가 컴파일되지 않으면 저장하지 않고 실패한다. `name` 을 빼면 엔진처럼 `BP_MHC_<캐릭터 이름>` 을 쓴다.
- 조립 뒤 다음 MCP 호출 순간에 에디터가 SIGSEGV 로 죽을 때가 있다(3회 중 1회, 결과는 저장된 뒤). [editor.md](editor.md) 의 크래시 절대로 처리한다.
- `set_body` 는 기준 프리셋의 치수를 복사한다. 결과는 기준과 정점마다 최대 약 5 cm 다르다.

## 저장 용량

- MetaHumanCharacter 원본 에셋(`MHC_*`)은 하나에 115~120 MB 라 GitHub 파일 한도 100 MB 를 넘는다. git 에서 빼고 필요하면 `from_preset` 으로 다시 만든다.
- 조립 결과(블루프린트와 메시)는 파일마다 50 MB 아래이고 원본 에셋을 참조하지 않는다. 플러그인 콘텐츠(`/MetaHumanCharacter/...`)와 Core Data 는 참조한다.

## 직접 스크립트

- MetaHuman 툴셋(`metahuman_toolset.metahuman.MetaHumanToolset`)은 만들기, 편집 세션, 체형, 피부 톤, 눈 색만 한다. 게임용 조립은 `MetaHumanCharacterEditorSubsystem` 의 `try_add_object_to_edit` 뒤 `build_meta_human(캐릭터, MetaHumanCharacterEditorBuildParameters)` 다.
- `try_add_object_to_edit` 로 등록한 캐릭터는 끝나면 `remove_object_to_edit` 로 푼다. 등록은 편집 데이터와 얼굴 텍스처 합성 모델을 에디터에 붙잡아 둔다.
- `build_meta_human` 은 결과를 돌려주지 않는다. 실패를 잡는 법은 [internals/metahuman.md](../internals/metahuman.md) 를 본다.
