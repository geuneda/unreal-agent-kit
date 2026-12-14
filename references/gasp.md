# Game Animation Sample(GASP)

- 원본 블루프린트는 고치지 않고 자식 블루프린트로 쓴다. 원본을 git 에서 빼면 다른 기기와 어긋나기 때문이다.
- `AC_VisualOverrideManager` 는 클라이언트에서 GameMode 를 못 찾아 외형을 None 으로 되돌린다. 멀티플레이 외형 교체는 자체 복제 컴포넌트로 한다.
- 캐릭터의 입력 상태(`CharacterInputState`)는 서버 RPC `UpdateInputState_Server` 로 서버에 간다.
- `-game` 실행에서 에디터 유틸리티 위젯(`EUW_*`)이 LogBlueprint 오류를 낸다. 게임과 무관하다. `--baseline` 으로 거른다.
- 스트레이프 모드에서 시선을 돌리면 액터 yaw 는 바로 바뀌지만 보이는 몸은 루트 뼈 오프셋으로 예전 방향을 본다. 몸 방향은 메시 `root` 뼈 회전의 +Y(right vector)로 구한다. 뒤로 걸어도 몸은 돌지 않는다.

## MetaHuman 에 GASP 동작 입히기

- 5.9 조립 결과의 컴포넌트는 Face(애님 `ABP_Face`), SkeletalMesh(의상), Body(애님 없음)다.
- Body 에 `anim_class=ABP_GenericRetarget` 와 `component_tags=["RTG_UEFN_to_Metahuman_nrw"]`(또는 `_ovw`)를 함께 넣는다(`assets.set_component_defaults`). 첫 태그가 리타기터 이름이다.
- 여성 체형도 `_nrw` 로 손발 뼈가 마네킹을 따라온다(발 0.2 cm, 손은 체형 차이만큼).
- 장갑: GASP 리타깃으로 움직이는 OPTIMIZED·MEDIUM 조립에서는 몸의 손 보조 뼈(`*_bulge_*`, `*_mcp_*`, `*_palm_*`, `*_metacarpal_slide_*` 등 140개)가 계산되지 않고 컴포넌트 원점에 있다. 몸 후처리 애님(`ABP_Body_PostProcess`)이 돌아도, LOD 를 0 으로 고정해도 같다.
- 그래서 이 뼈에 가중치가 있는 의상(장갑)은 손에서 바닥 가운데로 늘어난다. 손을 덮는 의상을 빼거나 손가락 뼈로 가중치를 옮긴다. 원점 근처 뼈는 `transform_from_bone_space` 로 찾는다.
