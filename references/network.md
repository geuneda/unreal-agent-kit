# 전용 서버와 복제

## 실행

- 전용 서버: 에디터 바이너리로 `<uproject> <맵> -server -nullrhi -saveddirsuffix=Server`. 쿠킹 없이 된다. 서버 빌드 조건은 [build.md](build.md) 를 본다.
- 단독 클라이언트 접속: 에디터 바이너리로 `<uproject> 127.0.0.1:<포트> -game -AgentMode ...`. `ue game` 은 엔진 인자를 앞에 두므로 접속 URL 을 첫 인자로 줄 수 없다.
- 전용 서버는 UDP 7777 을 다른 프로세스가 쓰면 경고 없이 7778 로 연다(`IpNetDriver listening on port 7778`). 7777 로 보낸 클라이언트는 20초 뒤 `Connection TIMED OUT`(받은 패킷 없음)으로 기본 맵에 돌아간다. 서버 로그의 실제 포트로 붙는다.
- 측정 스크립트는 클라이언트가 원하는 맵에 있는지 확인한다. 접속에 실패해도 기본 맵에서 측정이 돈다.

## 복제와 RPC

- 비신뢰 RPC 는 연결이 포화되면(`IsNetReady` 거짓) 경고 없이 버려진다(`NetDriver.cpp`). 연결의 틱당 허용량은 `CurrentNetSpeed x (1 / NetServerMaxTickRate)` 다. 기본 100 KB/s 면 30 Hz 서버에서 틱당 약 3.3 KB 다. 한 틱에 더 보내면 뒤 RPC 가 사라진다.
- 송신량을 게임이 직접 예산으로 정한다면 `[/Script/OnlineSubsystemUtils.IpNetDriver] MaxClientRate`, `MaxInternetClientRate` 와 `[/Script/Engine.Player] ConfiguredInternetSpeed`, `ConfiguredLanSpeed` 를 올린다.
- 버려지는지는 서버 송신량과 클라이언트 수신량을 따로 세어 비교하면 바로 드러난다.
- 동적 서브오브젝트(런타임에 붙인 복제 컴포넌트)의 Client RPC 는 클라이언트에 컴포넌트가 생긴 뒤 보낸다. 클라이언트 쪽 `BeginPlay` 에서 Server RPC 로 준비를 알리게 하면 순서가 맞는다.

## Steam

- 맥 에디터에서 Steamworks 호출이 널 포인터로 크래시: 모듈마다 `@loader_path` 의 `libsteam_api.dylib` 를 따로 올려, `SteamShared` 가 초기화한 사본과 내 모듈의 사본이 다르다. 내 모듈에서 `SteamAPI_InitEx`·`SteamGameServer_InitEx` 를 직접 부른다.
- `-nullrhi` 클라이언트와 최소화한 창은 위젯 `NativeTick` 이 돌지 않는다. 시간 제한과 접속 감시는 `FTSTicker` 나 서브시스템 틱에 둔다.
