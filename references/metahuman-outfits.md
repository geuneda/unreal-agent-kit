# MetaHuman 의상

```bash
ue run metahuman.import_package '{"file":"<.mhpkg>","destination":"/Game/<폴더>/Outfits/<팩>"}'
ue run metahuman.verify_package '{"file":"<.mhpkg>","destination":"/Game/<폴더>/Outfits/<팩>"}'
ue run metahuman.dress '{"character":"/Game/<폴더>/MHC_<이름>","slots":{"Outfits":["/Game/<폴더>/Outfits/<팩>/WI_<옷>"],"Hair":"/MetaHumanCharacter/Optional/Grooms/Bindings/Hair/WI_Hair_S_BuzzCut","Beard":""}}'
ue run metahuman.paint '{"blueprint":"/Game/<폴더>/<이름>/BP_<이름>","items":{"/Game/<폴더>/Outfits/<팩>/WI_<옷>":{"diffuse_color_1":"#1F2A44","WearMaskStrength":0.5}}}'
```

## 임포트와 확인

- `.mhpkg` 는 TCC 보호 폴더(`~/Downloads` 등) 밖에 둔다. 의상·그룸 팩(`assetType` 이 OutfitClothing, SkeletalClothing, Groom)만 받는다.
- `import_package` 는 팩이 이미 다 들어와 있으면 건너뛰고, 아니면 덮어써 다시 임포트한다. `"force":true` 면 검사 없이 덮어쓴다. `"expected":"<지문>"` 을 주면 팩 판이 다를 때 멈춘다(`mhpkg.fingerprint`).
- 임포트 직후의 결과는 믿지 않는다. 에디터를 다시 띄운 새 세션에서 `verify_package` 로 확인한다. `"wardrobe_items":["<팩 안 상대 경로>"]` 를 주면 그 경로가 의상 아이템인지도 본다.
- `verify_package` 가 팩에도 프로젝트에도 없는 패키지를 가리키는 참조를 보고하면 팩 결함이다. 다시 임포트해도 그대로다. 결과를 화면에서 보고 문제없으면 그 팩 판에 한해 `"allowed_missing":["<패키지 경로>"]` 로 허용한다.
- 임포트가 중간에 끊긴 팩은 지우지 않고 `force` 로 다시 임포트한 뒤 새 세션에서 확인한다.
- 의상 임포트 직후 엔진이 `libUnrealEditor-Zen` 의 curl 에서 SIGABRT 로 죽은 일이 있다. [editor.md](editor.md) 의 크래시 절대로 처리한다.
- 조립 결과는 팩의 텍스처와 머티리얼을 그대로 참조한다. 임포트 폴더를 지우거나 옮기지 않는다. 의상 4~5개인 캐릭터 하나가 4K~8K 텍스처 약 600 MB 를 끌어온다.

## 입히기

- 받은 의상 아이템(`WI_*`)은 모두 `Outfits` 칸(여러 개 선택)에 들어간다. 칸은 Hair, Eyebrows, Beard, Mustache, Eyelashes, Peachfuzz, Outfits, Top Garment, Bottom Garment, SkeletalMesh, Character 다.
- `dress` 의 칸 값이 목록이면 그 칸을 비우고 모두 입히고, 문자열이면 하나만 고르고, 빈 문자열이면 비운다.

## 색 바꾸기

- 같은 제작자의 팩(Fab 무료 OA_ 계열 옷·신발 등)은 재질에 `diffuse_color_1`(몸판·가죽), `diffuse_color_2`(소매·덧단·바늘땀·끈) 같은 색 값이 있다. 기본값 그대로면 여러 캐릭터가 같은 옷처럼 보인다.
- 이 값은 MetaHuman 인스턴스 파라미터(`get_instance_parameter_item_paths`)로 드러나지 않는다. `paint` 는 조립이 캐릭터마다 만드는 `Clothing/MI_<WI 이름>_<슬롯>` 인스턴스에 값을 넣고 저장한다. 팩 원본은 건드리지 않는다.
- `#RRGGBB`(sRGB)는 벡터, 숫자는 스칼라다. 모든 항목을 먼저 검사하고, 없는 파라미터가 하나라도 있으면 아무것도 쓰지 않는다. 다시 조립하면 인스턴스가 새로 생기므로 조립 뒤마다 다시 부른다.
- 무늬가 텍스처에 구워진 옷(체크 셔츠 등)은 무늬가 안 바뀐다. 조립이 인스턴스를 만들지 않는 옷도 있다(팩 재질을 그대로 씀).
- 색은 에디터 월드에 조립 블루프린트를 여러 개 세우고 `SceneCaptureToolset` `Capture`(월드 `refPath` 는 에디터 월드, `mode` BaseColor)로 한 장에 찍어 고른다. 값은 저장하지 않고 메모리에서만 바꿔 본다. 캐릭터 하나에 수 초라 PIE 보다 훨씬 빠르다.
- 에디터 월드는 애니메이션이 돌지 않아 손 보조 뼈를 쓰는 옷(소매가 긴 재킷 등)이 바닥으로 늘어나 보일 수 있다. PIE 에서는 정상이다.
