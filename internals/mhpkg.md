# 내부: 의상 팩(.mhpkg)

`scripts/ueagent/mhpkg.py` 와 `metahuman.import_package`, `verify_package` 를 고치기 전에 읽는다. `mhpkg.py` 는 `unreal` 없이 돌아서 에디터 밖 사전 검사와 에디터 안 확인이 같이 쓴다.

## 엔진 임포터 동작

- 팩은 zip 이다. `AssetImportTask`(automated, save)로 임포트하고, 결과는 의상 아이템 `WI_*`(MetaHumanWardrobeItem)와 Chaos 의상 에셋이다.
- 변형이 여럿인 팩은 변형마다 `<변형>/Manifest.json`, `<변형>/FileList.json` 이 있다. 임포터는 `FileList.json` 의 경로를 대상 폴더 아래에 그대로 둔다. zip 경로(`<변형>/WI_...`)와 결과 경로(`<대상>/WI_...`)가 달라서 완료 판정은 `FileList.json` 목록으로 한다.
- `Manifest.json` 에 `assetType` 이 없으면 엔진이 `CharacterAssembly` 로 보고 `/Game/MetaHumans` 로 들인다.
- 임포터는 `dependentPackages[0]` 폴더(`packageRedirects` 가 있으면 그 항목)를 원래 위치로 본다. 목록의 `.uasset` 마다 원래 경로 → `<대상>/<목록 경로>` 리다이렉트를 걸어 복사한 에셋을 다시 저장한다. 일부 팩은 공용 에셋(`/Game/MetaHumans/Common/...` 의 스켈레톤, 컨트롤 릭) 사본을 이렇게 참조시킨다.
- 엔진은 복사와 재저장 실패를 돌려주지 않고 리포트 로그로만 남긴다. 같은 세션의 레지스트리는 저장 전 상태를 보여 줄 수 있다. 그래서 확인은 새 세션에서 한다.

## 확인 방법과 이유

- 원래 경로가 프로젝트에 있으면 재저장이 실패해도 참조가 깨지지 않아 존재 검사로는 못 잡는다. 그래서 원래 경로 참조가 남았는지 본다.
- 팩이 싣지 않은 에셋을 가리키는 팩도 있다(셔츠 팩의 의상 에셋이 빠진 재질 변형을 소프트 참조로 가리킴, 엔진 AssetCheck 도 같은 것을 보고). 재임포트로 안 고쳐지므로 건너뛰기 판정에 넣지 않는다. 소프트 참조도 렌더 재질처럼 실제로 쓰일 수 있어 기본으로 실패시킨다.
- 누락 참조는 `/Game` 만이 아니라 엔진·플러그인 마운트도 본다(`/Script/` 네이티브 패키지는 뺀다). 존재 판정은 레지스트리 `get_assets_by_package_name` 으로 패키지 단위로 한다. `EditorAssetLibrary.does_asset_exist` 는 마지막 조각을 객체 이름으로 붙여, 객체 이름이 다른 패키지를 없다고 본다.
- 임포트 호출 동안 `LogMetaHumanSDK` 오류, 누락 파일 경고, `LogSavePackage` 저장 실패가 새로 찍히거나 `imported_object_paths` 가 비면(AssetTools 가 팩토리 전에 거부) 실패다.
- 덮어쓰기 전에 팩 CRC 를 확인한다. 손상된 멤버가 멀쩡한 파일을 덮지 않게 한다. 지문은 zip 멤버 이름·CRC·크기다. `expected` 는 목록을 읽은 같은 열기에서 확인한다.

## 사전 검사

엔진이 복사를 끝낸 뒤에야 알리거나 알리지 않는 입력을 먼저 거부한다.

| 거부하는 입력 | 엔진 동작 |
|---|---|
| 어느 목록도 쓰지 않는 멤버(디렉터리 항목 포함) | 복사한 뒤 미사용 항목 오류 |
| 변형 둘이 같은 대상 경로 | 변형마다 다시 저장해 나중 변형이 덮어씀 |
| 목록 파일을 다른 목록 파일이 폴더로 씀 | 둘 다 못 만들고 다른 파일은 계속 덮어씀 |
| 압축 해제 크기 2^31-1 바이트 초과 | 그 멤버만 읽지 않고 나머지는 복사 |
| 0바이트 멤버 | 빈 파일을 대상에 씀 |
| 역슬래시, 빈 조각, `.`, `..`, 맨 앞 `~` | `NormalizeFilename`·`CollapseRelativeDirectories` 로 정규화해 찾지만 미사용 항목은 원래 `Entry.Path` 로 지움, `~` 는 홈 경로로 펼침 |
| `.uasset` 이 아닌 목록 항목 | 완료 확인이 `.uasset` 대응표만 봄 |

받은 무료 팩 49개(파일 3520개)는 목록이 모두 `.uasset` 이었다. `.ubulk` 같은 부속 파일이 든 팩이 생기면 확인 범위를 넓힌다.
