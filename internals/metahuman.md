# 내부: MetaHuman 조립

`scripts/ueagent/metahuman.py` 의 만들기·조립·체형·입히기를 고치기 전에 읽는다.

## 실패 판정

- `build_meta_human` 은 결과를 돌려주지 않고 실패를 로그로만 알린다(`LogMetaHumanCharacterEditor: Error:`, 메시지 로그 `MetaHuman` 은 출력 로그에 `MetaHuman: Error:` 로 복사된다).
- 액터 블루프린트를 먼저 쓰고 기존 것을 재사용하므로 컴포넌트 검사로는 재빌드 실패를 못 잡는다. 그래서 호출 전후로 `FLUSHLOG` 뒤 `Engine.LogSubsystem.GetLogEntries`(pattern)로 오류 줄 수를 비교한다.
- 리그·텍스처 클라우드 요청의 실패(`CS_Fail` 알림)도 같은 오류 줄을 남겨 같은 방법으로 잡는다.
- 엔진 호출 중 블루프린트 오류는 Python 예외로 따로 올라온다. 공용 폴더 오류는 MetaHuman 로그로는 "성공"이었다.
- 생성 블루프린트의 컴파일 실패는 메시지 로그에 Warning 으로만 남는다. 저장 전에 `BP_<이름>` 을 컴파일해 본다.

## 텍스처와 리그

- 리그 상태(`GetRiggingState`)는 Python 에 없다.
- `has_high_resolution_textures` 는 `get_editor_property` 로 읽는다(메서드처럼 부르면 TypeError). 얼굴이나 몸 한쪽만 받아도 true 라서 완료 판정에 쓰지 않는다. `can_build_meta_human` 도 이 표시를 본다. 빠진 텍스처를 그대로 조립하면 엔진이 몸 텍스처를 기본값으로 채운다.
- 완료 판정: `synthesized_face_textures_info` 와 `high_res_body_textures_info`(저장되는 정보)의 `size_x` 를 `skin_settings.desired_texture_sources_resolutions` 와 비교한다. 해상도 enum 값이 픽셀 수다(`RES2K.value == 2048`).
- 엔진 `NeedsToDownloadTextureSources` 는 대표 8종만 본다. 다운로드는 얼굴 9종과 몸 11종을 요청하고 한 장이 실패해도 나머지를 저장한다. 그래서 20종을 모두 본다(대응표는 `RequestTextureSources`, 애니메이션 맵 6종은 `face_animated_maps`, 속옷·가슴 맵은 몸 albedo·normal·cavity·masks).
- 프리셋은 얼굴 1024 에 몸 정보가 없다. `from_preset` 은 텍스처가 다 받아진 뒤에만 리그 누락을 판단한다.

## Save on Compile 읽기

- `BlueprintEditorSettings` 는 Python 에 노출되지 않는다. `find_object` 로 얻은 CDO 에서 C++ 이름(`SaveOnCompile`)으로 읽어도 enum 변환에 실패한다. ini 는 계층(사용자 `Config/UserEditorPerProjectUserSettings.ini` 포함)과 실행 중 변경 때문에 현재 값과 다를 수 있다.
- 콘솔 `GET BlueprintEditorSettings SaveOnCompile` 은 현재 CDO 값을 카테고리 없이 로그에 쓴다(`[시각][프레임]SoC_Never`). MCP 로그 조회로 읽으면 늦게 반영돼 가끔 못 찾았다(일괄 조립 48개 중 1번).
- 그래서 `REDIRECTTOFILE <Saved 아래 상대 경로> GET ...` 로 받는다. 돌아오기 전에 플러시하므로 조립 직전에 호출마다 새 파일 이름으로 받아 동기로 읽고 지운다. `-NOLOGTIMES` 실행처럼 시각 접두사가 없는 줄도 받는다.

## 그 밖

- `common_folder_path` 에 프로젝트 폴더를 주면 엔진 ControlRig 오류(`Face_ControlBoard_CtrlRig` 의 "Cannot break link ...")로 실패했다. 주면 엔진이 공용 에셋을 그 폴더에 복제하고 결과가 복제본을 참조해 그 폴더도 저장해야 한다. 그래서 `build` 는 공용 폴더를 받지 않는다.
- 체형 복사: `get_body_constraints` 는 편집 등록(`try_add_object_to_edit`) 뒤에만 값을 준다. 프리셋의 치수 제약은 모두 `is_active` false 라서 모두 활성으로 바꿔 `set_body_constraints` 뒤 `commit_body_state` 한다. `compare_body_state` 의 허용 오차는 정점 거리(cm)이고 어긋난 정점마다 Error 를 로그에 남긴다.
- 입히기: `MetaHumanInstance` 에는 선택을 지우는 함수가 없다. `set_single_slot_selection(칸, MetaHumanPaletteItemKey())` 로 비운 뒤 `try_add_slot_selection` 으로 하나씩 더한다. 같은 칸에 이미 등록된 의상 키는 다시 쓴다.
