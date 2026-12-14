# 캡처, 녹화, 성능

## 캡처

- `pie.capture '{"name":"<이름>"}'` 는 엔진 콘솔 `Agent.Capture` 로 `Saved/Agent/<이름>.png` 와 `.json` 을 쓴다. 이름은 `[A-Za-z0-9_.-]` 만 쓴다. 어느 월드에서 불러도 첫 게임 뷰포트만 찍는다.
- 다른 월드나 정면 외형은 `pie.shot '{"name":"<이름>","player_id":256,"world":2,"angle":30}'` 다. 엔진 `SceneCaptureToolset.Capture` 로 화면 밖에서 렌더한다. 보이는 몸(루트 뼈)이 향한 쪽에서 `angle` 만큼 돈 자리에 카메라를 둔다. 시간 누적이 없어 그림자에 점 노이즈가 낀다. 외형 확인에는 충분하다. 직접 부르면 `call_tool` 결과의 `image.data` 에 PNG 가 base64 로 온다.
- 재질 누락은 `"mode":"BaseColor"`(조명과 상관없는 알베도)로 본다. 역광이나 그림자에 묻히지 않고 엔진 기본 격자 재질이 그대로 드러난다.
- AgentMode 가 아닌 화면 밖 캡처는 TSR 이력이 없어 디더 노이즈가 낀다. AgentMode 의 `Agent.Capture` 와 녹화는 깨끗하다.
- 창(UMG)이 안 찍힌다: `Agent.Capture`(`pie.capture`)는 엔진이 UI 없이 찍는다. 클라이언트 월드에 콘솔 `shot showui` 를 보내면 에디터 창 전체가 `Saved/Screenshots/MacEditor/ScreenShot<번호>.png` 로 찍히니 PIE 뷰포트 영역만 잘라 쓴다(`sips -c <높이> <너비> --cropOffset <y> <x>`).
- `-AgentCapture` 는 월드가 시작되자마자(시간을 멈추고 비동기 작업을 기다린 뒤) 찍는다. 시간이 지난 장면은 이것으로 못 찍는다. PIE 에서 `pie.shot` 을 쓴다.

## 녹화

- `pie.record_start` 가 돌려준 id 를 `pie.record_stop '{"recording_id":"<id>"}'` 에 넘기면 MP4 경로를 준다. 영상은 `Saved/Recordings` 에 쌓이고 오래된 것부터 지워진다. 남길 영상은 옮긴다.
- 영상은 한 장짜리 요약으로 본다: `ffmpeg -i <영상.mp4> -vf "fps=2,scale=480:-1,tile=4x3" -frames:v 1 <요약.png>`.

## 성능

- `-AgentPerf=<초>` 구간은 `-AgentCapture` 뒤에 시작한다. `Saved/Agent/<이름>.perf.json` 에 frame, game, render, gpu 의 avg, p50, p95, p99, max(ms)를 쓴다. `ue game` 이 끝나면 한 줄로 요약한다.
- 움직이는 인스턴스 수백~수천 개(ISM, 스킨드 메시)가 Lumen 장면에 들어가면 GPU 가 크게 오른다(군중 1,000에서 13 → 78 ms). `ShowFlag` 로 숨겨도 장면에 남아 비용이 그대로다. `r.DynamicGlobalIlluminationMethod 0` 실행과 비교해 확인한다.
- 군중 컴포넌트에는 `SetAffectDistanceFieldLighting(false)`, `SetAffectDynamicIndirectLighting(false)`, `SetVisibleInRayTracing(false)` 를 둔다.

## AnimToTexture(실험)

- 데이터 에셋에 빈 텍스처 에셋을 미리 만들어 넣어야 굽는다. 없으면 조용히 실패한다.
- 정적 메시 LOD0 에 축소 설정을 걸면 굽기 뒤 빌드에서 축소가 일어난다. 뼈 인덱스·가중치 UV 가 보간되어 정점이 가시처럼 늘어난다.
- 그래서 스켈레탈 메시 LOD 를 `regenerate_lod` 로 만들고, 낮은 LOD 를 `convert_skeletal_mesh_to_static_mesh(mesh, path, lod)` 로 바꿔 `skeletal_lod_index` 를 맞춰 굽는다.
- 재질은 `MF_BoneAnimation`(재질 속성 입출력)을 쓴다. `update_material_instance_from_data_asset` 이 텍스처·UV 채널 스위치를 채운다. 인스턴스 커스텀 데이터 0, 1 이 Frame, PrevFrame 이다.
