# Fab 에셋 받기 (FabToolset)

엔진 Fab 플러그인의 `FabToolset.FabToolset` 으로 Fab 을 검색하고, 계정 라이브러리의 에셋을 열린 프로젝트에 넣는다. 런처가 필요 없다. Unreal MCP 의 Experimental 툴셋이라 엔진 판마다 바뀔 수 있다.

## 부르기

도구 이름은 C++ 함수 이름이다. 메타 도구 `call_tool` 로 부른다.

```bash
ue call call_tool '{"toolset_name":"FabToolset.FabToolset","tool_name":"SearchFabMyLibrary","arguments":{"keywords":"forest","assetFormats":"unreal-engine","count":12}}'
ue call call_tool '{"toolset_name":"FabToolset.FabToolset","tool_name":"InstallFabListing","arguments":{"listingId":"<id>","assetFormat":"unreal-engine","engineVersion":"UE_5.8","distributionMethod":"asset_pack","title":"<title>"}}'
```

| 도구 | 하는 일 |
|---|---|
| `SearchFabMyLibrary` | 계정 라이브러리 검색. 결과마다 `installable`, `installOptions`, `fabUrl` |
| `SearchFabListings`, `SearchFabSellers` | Fab 전체 검색. 로그인 없이 된다 |
| `GetFabListingDetails` | 설명, 태그, 평점. 파일 크기는 없다 |
| `InstallFabListing` | 받기 시작. 고른 `installOptions` 값을 그대로 넘긴다 |
| `FabSignIn` | 기본 브라우저에 Epic 로그인 창을 연다 |

## 함정

- `ue call FabToolset.FabToolset.<도구>` 가 "Unknown tool" 이다: 최상위 도구로 등록되지 않는다. `call_tool` 로 부른다.
- 팩이 지원 목록에 이 엔진을 적지 않았다: 콘텐츠는 새 엔진에서 열린다. `installOptions` 의 `engineVersion` 이 이 에디터 이하에서 가장 새 판이므로 그대로 받는다.
- `installable` 이 false 다: complete_project, 이 엔진 빌드가 없는 code_plugin, 엔진 설치형은 이 도구로 못 넣는다. complete_project 는 런처에서 프로젝트로 받아 필요한 폴더만 옮긴다.
- "Not signed in to Fab": `ue editor` 로 띄운 에디터에는 런처 교환 코드가 없다. 처음 한 번 `FabSignIn` 을 부르고 사용자가 브라우저에서 로그인한다. 그 뒤로는 에디터를 다시 띄워도 저장된 로그인으로 붙는다(로그 `Logging in using persist`, `User logged in`).
- 받기가 EULA 를 이유로 거부된다: 계정이 그 라이선스의 약관(Fab Standard 는 Fab EULA, 옛 UE 마켓 라이선스는 Epic Content License Agreement)에 아직 동의하지 않았다. 도구로는 동의할 수 없어 사용자가 창 있는 에디터의 Fab 탭에서 아무 항목이나 Add to library 나 Download 를 한 번 누른다(라이선스마다 한 번).
- 사기, 라이브러리에 담기, 게시는 도구가 못 한다: fab.com 에서 한다. 무료 팩은 담지 않아도 `SearchFabListings` 결과로 바로 받는다. 기간 한정 무료(`limitedTimeFree`)만 먼저 담는다.
- 18+ 팩이 검색에 안 나오거나 거부된다: 도구는 계정의 성인 콘텐츠 설정과 연령 등급을 따른다. 연령 등급 거부(`age rating does not allow it`)는 다시 해도 같다.
- 받기가 끝났는지 모른다: `InstallFabListing` 은 시작만 하고 `handed-to-editor` 를 돌려준다. 완료는 로그의 `Fab workflow completed for asset <id>`, 실패는 `cancelled` 다. 진행은 `Requiring N files` 와 `Constructing file` 줄 수로 본다.
- 파일은 시스템 임시 폴더의 `FabLibrary/<listingId>/` 에 쌓였다가 끝에 `Content/<팩 폴더>/` 로 옮겨진다. 임시 폴더가 있는 디스크에도 팩 크기만큼 자리가 있어야 한다.
- 받기를 시작하면 에디터 로그가 갈린다: 설치기(BuildPatch)가 같은 이름으로 로그를 새로 열어 그때까지의 기록은 `-backup-<시각>.log` 로 밀린다. 새 파일은 앞쪽이 NUL 이라 `grep` 이 바이너리로 본다. `grep -a` 를 쓴다.
- 이때 `ue log` 의 `LogLinker: AddRedirectList(...BuildPatchInstallerLib...)` 오류는 설치기 잡음이다.
- 받은 뒤 플러그인 검사(`Scanning N assets for plugin dependencies`)가 0개로 끝날 수 있다. 꺼진 플러그인이 필요한지는 에셋을 몇 개 불러 로그로 본다.
- 2.7 GB 팩(파일 423개)에 약 31분 걸렸다. 에디터 메모리는 거의 늘지 않았다.

## 받은 뒤 확인

```python
assets = unreal.AssetRegistryHelpers.get_asset_registry().get_assets_by_path("/Game/<팩 폴더>", recursive=True)
ok = [unreal.EditorAssetLibrary.load_asset(str(a.package_name)) is not None for a in assets[:16]]
```

개수와 클래스를 세고, 몇 개를 불러 새 로그 줄에 Error 가 없는지 본다. 팩 데모 맵은 무거우니 처음에는 열지 않는다.
