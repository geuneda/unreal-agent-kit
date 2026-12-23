# 빌드와 C++

## 가장 싼 확인부터 (엔진 unreal-build-diagnosis 요약)

| 바꾼 것 | 확인 |
|---|---|
| `.Build.cs`, `.Target.cs`, `.uproject` 플러그인 | `Build.sh <타깃> Mac Development -Project=<프로젝트> -Mode=JsonExport -OutputFile=<json>` |
| `.cpp` 하나 | `clangd --check=<파일>`(compile_commands.json 필요), 또는 `Build.sh ... -SingleFile=<파일>` |
| 모듈 하나 | `Build.sh ... -Module=<모듈> -NoLink` |
| 전체 | `ue build`(`<프로젝트>Editor` Development) |

- `'X.h' file not found` 는 X.h 를 가진 모듈이 Build.cs 의존성에 없다는 뜻이다.
- UHT 오류가 나면 컴파일 전에 멈춘다. 고치면 두 번째 오류 묶음이 나올 수 있다.

## 함정

- clangd 가 언리얼 헤더를 몰라 가짜 오류를 낸다. `ue compdb`(약 3초, 프로젝트 소스만)를 실행하면 진단이 정확해진다. `.cpp` 를 새로 추가하면 빌드를 한 번 한 뒤 다시 실행한다. 생성 파일 `compile_commands.json` 은 git 에서 뺀다.
- 기능 폴더 include(`"Game/MyGameMode.h"`)를 못 찾으면 Build.cs 에 `PublicIncludePaths.Add(ModuleDirectory);` 를 넣는다.
- 맥에는 Live Coding 이 없다. C++ 클래스를 바꾸면 에디터를 닫고 빌드한 뒤 다시 연다.
- Launcher 판 엔진에는 Server 타깃이 없다. 전용 서버 빌드는 소스 빌드 엔진이 필요하다. 맥에서 Win64 로 크로스 빌드할 수 없다.
- unity 빌드에서만 나는 이름 충돌(익명 네임스페이스의 같은 함수 이름): 평소 `ue build` 는 adaptive unity 가 작업 중인 `.cpp` 를 묶음에서 빼서 놓칠 수 있다. unity 를 쓰는 모듈이면 `ue build -DisableAdaptiveUnity` 로 작업 파일을 빼지 않는 구성에서도 확인한다.
- `SweepSingle*` 에서 `FCollisionQueryParams::bFindInitialOverlaps = false` 를 줘도 시작부터 겹친 물체가 맞은 것으로 나온다: 5.9 단일 쿼리는 PreFilter 만 쓰고 이 값은 PostFilter 가 처리한다. `SweepMulti*` 를 쓰고 첫 결과를 고른다.
