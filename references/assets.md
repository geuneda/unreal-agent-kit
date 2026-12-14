# 블루프린트 기본값과 에셋

## 블루프린트 기본값

`ue run assets.set_defaults '{"blueprint":"/Game/<경로>","values":{"<프로퍼티>":"/Game/<에셋>"}}'`

- modify, 값 설정, 컴파일, 저장까지 하고 읽은 값을 돌려준다. CDO 값만 바꾸면 PIE 가 옛 값을 쓴다. 직접 할 때는 `bp.modify()`, `cdo.modify()`, 값 설정, `compile_blueprint`, `save_loaded_asset(bp, only_if_is_dirty=False)` 순서다.
- `/` 로 시작하는 문자열은 에셋으로 불러온다. 블루프린트 에셋은 생성 클래스로 바꾼다.
- 컴포넌트 값은 `assets.set_component_defaults '{"blueprint":"/Game/<경로>","component":"Body","values":{...}}'` 다. 읽기는 `assets.get_defaults '{"blueprint":"/Game/<경로>","names":["<프로퍼티>"]}'` 다.
- 서로 기대는 값은 한 번에 넣고 컴파일은 값을 다 넣은 뒤 한 번 한다. 예: 컴포넌트에 애님 클래스만 넣고 컴파일하면 미리보기 인스턴스의 애님 블루프린트가 빈 `ComponentTags[0]` 를 읽어 RuntimeError 가 난다.
- `BlueprintEditorLibrary.compile_blueprint` 는 성공 여부(bool)를 돌려준다. 실패면 저장하지 않는다.
- 컴포넌트 템플릿은 `SubobjectDataSubsystem.k2_gather_subobject_data_for_blueprint` 로 찾고 `SubobjectDataBlueprintFunctionLibrary.get_associated_object` 로 꺼낸다(`get_object` 는 폐기 예정). 템플릿 이름 끝에 `_GEN_VARIABLE` 이 붙는다.

## FBX 임포트

- 5.9 는 Interchange 가 기본이다. 레거시 `FbxImportUI` 를 쓰려면 `Interchange.FeatureFlags.Import.FBX 0` 을 켜고 끝나면 되돌린다.
- 애니메이션만 들이려고 `import_mesh=False`, `mesh_type_to_import=FBXIT_ANIMATION`, `original_import_type=FBXIT_ANIMATION`, `skeleton` 을 줘도 메시가 든 FBX 는 스켈레탈 메시, 피직스 에셋, `<이름>_Anim` 을 함께 만든다. 남는 메시와 피직스 에셋을 지우고 `_Anim` 을 원래 이름으로 바꾼다.
- 텍스처를 품은 FBX 는 원본 옆에 `<파일>.fbm` 폴더를 푼다. 원본 폴더를 더럽히지 않으려면 작업 폴더로 복사해서 들인다.
- `AssetImportTask.save=True` 는 들인 메시만 저장하고 같이 만든 Skeleton 은 저장하지 않는다. 다시 띄우면 메시와 애니메이션이 골격을 잃는다. 첫 메시를 들인 뒤 `save_loaded_asset(mesh.skeleton)` 을 부른다.
- 깨진 메시 위에 다시 들이면 넘겨 준 골격을 무시하고 새 골격을 만든다. 폴더를 지우고 처음부터 들인다.

## 에셋 만들기

- 같은 세션에서 에셋 폴더를 지우고 같은 이름으로 다시 만들면 `create_asset` 이 None 을 돌려줄 때가 있다(지운 객체가 메모리에 남음). 에디터를 다시 띄우고 만든다.
- 복제한 맵은 `save_asset(맵, only_if_is_dirty=False)` 로 저장한 뒤 연다. 저장하지 않으면 `load_map` 이 None 이다.
- 배열 원소 구조체를 바로 고치면 "temporary value" 오류가 난다. 배열을 `list()` 로 복사하고 원소를 고쳐 다시 넣은 뒤 배열을 통째로 설정한다(`SkeletalMesh.materials` 등).
- `DataAssetFactory` 는 `data_asset_class` 를 줘야 원하는 데이터 에셋을 만든다.
- 재질 함수 핀 이름은 `get_material_function_inputs/outputs` 결과의 `get_editor_property("name")` 이다.
