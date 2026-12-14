# 내부: 에디터 수명

`scripts/uekit/editor.py`, `mcp.py`, `project.py`, `scripts/ue` 를 고치기 전에 읽는다. 코드만 봐서는 안 보이는 이유만 적는다.

## 신원 확인

- 엔진 인스턴스 기록(`~/Library/Application Support/Epic/UnrealEngine/Instances/<pid>.json`)은 엔진 초기화가 끝난 뒤에야 써진다. 5.9 맥에서는 `ready` 와 `ports` 가 비어 있다. 강제 종료 뒤 남은 파일의 pid 는 다른 프로세스가 다시 쓸 수 있다. 그래서 신원 판정에 쓰지 않고 로그 경로만 읽는다.
- `ps` 의 커맨드라인은 인자 경계가 없는 문자열이라 신원 판정에 맞지 않는다.
- 그래서 MCP 로 에디터 Python 에 pid, 열린 `.uproject`, 엔진 커맨드라인(`unreal.SystemLibrary.get_command_line()`)을 묻는다. 포트만 보고 붙으면 다른 프로젝트의 에디터에 쓸 수 있으므로 작업마다 같은 세션에서 `.uproject` 를 대조한다.
- 직접 띄운 프로세스는 표시 인자(`-UeAgentKit=<프로젝트 해시>-<난수>`), 실행 파일 경로, "실행 파일 + 프로젝트 경로"로 시작하는 커맨드라인으로 찾는다. 에디터의 프로젝트 전환은 커맨드라인을 새 프로세스에 물려주므로 표시 인자만으로는 부족하다.
- pid 만 보면 재사용된 pid 에 신호를 보낼 수 있다. `proc_pid_rusage` 의 시작 시각(`ri_proc_start_abstime`)을 같이 본다. `stop --force` 는 이것으로 같은 인스턴스인지 확인하고 SIGTERM, 30초 뒤 SIGKILL 을 보낸 뒤 사라졌는지 확인한다.
- 엔진이 스스로 재시작하면 프로젝트 인자가 `<엔진>/Engine/Binaries/Mac` 기준 상대 경로(`../../../../../...`)로 들어온다. 비교 전에 이 기준으로 정규화한다.
- Python `os.kill(pid, 0)` 은 POSIX 에서는 생존 확인이지만 Windows 에서는 프로세스를 끝낸다. 프로세스 확인은 커맨드라인으로 한다(맥: `ps -ww -o command= -p <pid>`).

## 실행

- `open -a` 는 `-n` 이 없으면 이미 열린 앱을 다시 쓴다.
- 닫은 직후 다시 띄우면 MCP 포트가 남아 "HttpListener unable to bind" 로 실패한다. 포트가 빌 때까지 기다린다.
- MCP 는 엔진 초기화가 끝나기 전에도 답한다. 준비 판정은 로그의 `(Engine Initialization) Total time` 과 MCP 응답을 함께 본다.
- 같은 이름의 프로젝트가 동시에 뜨면 엔진은 잠긴 기본 로그 대신 `<이름>_2.log` 를 쓴다. 수정 시각으로는 어느 프로세스의 로그인지 모른다. 그래서 `-abslog` 로 프로젝트별 로그를 정한다. 에디터 안 프로젝트 전환은 이 인자도 물려받는다.
- 커맨드렛은 `-saveddirsuffix=Batch` 와 MCP 자동 시작 끄기를 붙인다. 일반 에디터와 자동 복구 기록, MCP 포트가 겹치기 때문이다.
- `ue game` 은 `DefaultViewportMouseCaptureMode=NoCapture` 를 ini 덮어쓰기로 준다. 없으면 실제 마우스가 성능 실행의 시점을 돌린다.

## MCP 호출

- `execute_python` 결과는 `{"returnValue": "<JSON 문자열>"}` 로 한 번 감싸 온다. `ue` 가 풀어서 출력한다.
- 에디터 Python 은 한 번 import 한 패키지를 들고 있다. 위치를 옮기면 `importlib.reload` 가 "spec not found" 로 실패한다. 그래서 `ue run` 은 도우미 소스를 스크립트에 담아 보낸다. 에디터가 TCC 보호 폴더의 키트 파일을 읽지 않는 효과도 있다.
- 바쁨 거부("Not run: ... slow task")는 `isError: true` 로 온다. 같은 문구로 시작하는 정상 결과와 구분한다. 신원 확인에서 한 번 바쁨을 본 뒤의 요청 시간 초과도 바쁨으로 본다.
