import math
import os
import re
import time
import uuid

import mhpkg
import unreal

METAHUMAN_ERRORS = r"(LogMetaHumanCharacterEditor|MetaHuman): Error:"
FACE_SOURCES = {
    "BASECOLOR": "face_albedo", "NORMAL": "face_normal", "CAVITY": "face_cavity",
    "BASECOLOR_ANIMATED_CM1": "face_animated_maps", "BASECOLOR_ANIMATED_CM2": "face_animated_maps", "BASECOLOR_ANIMATED_CM3": "face_animated_maps",
    "NORMAL_ANIMATED_WM1": "face_animated_maps", "NORMAL_ANIMATED_WM2": "face_animated_maps", "NORMAL_ANIMATED_WM3": "face_animated_maps",
}
BODY_SOURCES = {
    "BODY_BASECOLOR": "body_albedo", "BODY_NORMAL": "body_normal", "BODY_CAVITY": "body_cavity",
    "BODY_UNDERWEAR_BASECOLOR": "body_albedo", "BODY_UNDERWEAR_NORMAL": "body_normal", "BODY_UNDERWEAR_MASK": "body_masks",
    "CHEST_BASECOLOR": "body_albedo", "CHEST_NORMAL": "body_normal", "CHEST_CAVITY": "body_cavity",
    "CHEST_UNDERWEAR_BASECOLOR": "body_albedo", "CHEST_UNDERWEAR_NORMAL": "body_normal",
}
FLOAT32_MAX = 3.4028234663852886e38
IMPORT_PROBLEMS = r"LogMetaHumanSDK: (Error:|Warning: Failed to find expected file)|LogSavePackage: Error:"


async def call_tool(name, **_arguments):
    raise RuntimeError(f"call_tool({name}) is only available when called through `ue run`")


def _open(character_path):
    character = unreal.load_asset(character_path)
    if not isinstance(character, unreal.MetaHumanCharacter):
        raise ValueError(f"no MetaHuman character at {character_path}")
    subsystem = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
    if subsystem.is_object_added_for_editing(character):
        return character, subsystem, False
    if not subsystem.try_add_object_to_edit(character):
        raise RuntimeError(f"could not open {character_path} for editing, the reason is in the editor log (LogMetaHumanCharacterEditor)")
    return character, subsystem, True


def _buildable(character, subsystem):
    if not subsystem.can_build_meta_human(character, True):
        raise RuntimeError(f"{character.get_name()} cannot be built yet, the reason is in the editor log (LogMetaHumanCharacterEditor)")


def _missing_textures(asset):
    wanted = asset.get_editor_property("skin_settings").get_editor_property("desired_texture_sources_resolutions")
    face = asset.get_editor_property("synthesized_face_textures_info")
    body = asset.get_editor_property("high_res_body_textures_info")
    sources = ([(face, name, getattr(unreal.FaceTextureType, name), field) for name, field in FACE_SOURCES.items()]
               + [(body, name, getattr(unreal.BodyTextureType, name), field) for name, field in BODY_SOURCES.items()])
    return [name for info, name, key, field in sources
            if key not in info or info[key].get_editor_property("size_x") != wanted.get_editor_property(field).value]


async def _log_lines(pattern):
    unreal.SystemLibrary.execute_console_command(None, "FLUSHLOG")
    return await call_tool("Engine.LogSubsystem.GetLogEntries", logCategory="", pattern=pattern,
                           maxEntries=0, logFilePath="", maxCharsPerEntry=300)


async def _errors():
    return await _log_lines(METAHUMAN_ERRORS)


def _save_on_compile():
    name = f"Agent/save-on-compile-{uuid.uuid4().hex}.txt"
    path = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), name)
    unreal.SystemLibrary.execute_console_command(None, f"REDIRECTTOFILE {name} GET BlueprintEditorSettings SaveOnCompile")
    try:
        with open(path, "rb") as file:
            data = file.read()
    except OSError as error:
        raise RuntimeError(f"could not read the Save on Compile output {path}: {error}, nothing was built") from error
    finally:
        if os.path.exists(path):
            os.remove(path)
    text = data.decode("utf-16-le", "replace") if b"S\x00o\x00C\x00_" in data else data.decode("utf-8", "replace")
    found = re.findall(r"SoC_\w+", text)
    if not found:
        raise RuntimeError("could not read Save on Compile from the editor, nothing was built")
    return found[-1]


async def _fail_on_new_errors(known, step):
    new_errors = (await _errors())[known:]
    if new_errors:
        raise RuntimeError(f"{step} reported errors, nothing was saved: {new_errors}")


def _rig(subsystem, asset, rig_type):
    subsystem.request_auto_rigging(asset, unreal.MetaHumanCharacterAutoRiggingRequestParams(
        rig_type=getattr(unreal.MetaHumanRigType, rig_type), report_progress=False, blocking=True))


async def from_preset(preset, character, rig_type="JOINTS_ONLY", resume=False):
    library = unreal.EditorAssetLibrary
    fresh = not library.does_asset_exist(character)
    if not fresh and not resume:
        raise ValueError(f"{character} already exists, pass resume=true to finish rigging and textures on it")
    if fresh and library.duplicate_asset(preset, character) is None:
        raise ValueError(f"could not copy {preset} to {character}")
    asset, subsystem, added = _open(character)
    try:
        started = time.time()
        known_errors = len(await _errors())
        if fresh:
            _rig(subsystem, asset, rig_type)
            await _fail_on_new_errors(known_errors, "auto-rigging")
        if fresh or _missing_textures(asset):
            subsystem.request_texture_sources(asset, unreal.MetaHumanCharacterTextureRequestParams(report_progress=False, blocking=True))
            await _fail_on_new_errors(known_errors, "texture download")
        missing = _missing_textures(asset)
        if missing:
            raise RuntimeError(f"texture sources are still missing after the download: {missing}, nothing was saved")
        if not fresh and not subsystem.can_build_meta_human(asset, False):
            _rig(subsystem, asset, rig_type)
            await _fail_on_new_errors(known_errors, "auto-rigging")
        _buildable(asset, subsystem)
        if not library.save_asset(character, only_if_is_dirty=False):
            raise RuntimeError(f"could not save {character}")
        return {"character": character, "seconds": round(time.time() - started, 1)}
    finally:
        if added:
            subsystem.remove_object_to_edit(asset)


async def build(character, folder, name="", pipeline="OPTIMIZED", quality="MEDIUM"):
    asset, subsystem, added = _open(character)
    try:
        name = name or asset.get_name()
        missing = _missing_textures(asset)
        if missing:
            raise RuntimeError(f"{character} is missing texture sources {missing}, run from_preset with resume=true")
        _buildable(asset, subsystem)
        known_errors = len(await _errors())
        save_on_compile = _save_on_compile()
        if save_on_compile != "SoC_Never":
            raise RuntimeError(f"Save on Compile is {save_on_compile}, so the engine would save the generated blueprint before it is checked. "
                               "Set Editor Preferences > Blueprint Editor > Compiler > Save on Compile to Never and build again")
        started = time.time()
        subsystem.build_meta_human(asset, unreal.MetaHumanCharacterEditorBuildParameters(
            pipeline_type=getattr(unreal.MetaHumanDefaultPipelineType, pipeline),
            pipeline_quality=getattr(unreal.MetaHumanQualityLevel, quality),
            absolute_build_path=folder, name_override=name, common_folder_path=""))
        await _fail_on_new_errors(known_errors, "the build")
        output = f"{folder}/{name}"
        blueprint_path = f"{output}/BP_{name}"
        blueprint = unreal.load_asset(blueprint_path)
        if not isinstance(blueprint, unreal.Blueprint) or not unreal.BlueprintEditorLibrary.compile_blueprint(blueprint):
            raise RuntimeError(f"{blueprint_path} is missing or did not compile, nothing was saved")
        if not unreal.EditorAssetLibrary.save_directory(output, only_if_is_dirty=False, recursive=True):
            raise RuntimeError(f"could not save {output}")
        assets = unreal.AssetRegistryHelpers.get_asset_registry().get_assets_by_path(output, True)
        return {"blueprint": blueprint_path, "assets": len(assets), "seconds": round(time.time() - started, 1)}
    finally:
        if added:
            subsystem.remove_object_to_edit(asset)


async def set_body(character, reference, tolerance=5.0):
    asset, subsystem, added = _open(character)
    try:
        source, _, source_added = _open(reference)
        try:
            constraints = list(subsystem.get_body_constraints(source))
            for constraint in constraints:
                constraint.set_editor_property("is_active", True)
            subsystem.set_body_constraints(asset, constraints)
            subsystem.commit_body_state(asset)
            if not subsystem.compare_body_state(asset, source, tolerance):
                raise RuntimeError(f"the body of {character} still differs from {reference} after copying its measurements")
            if not unreal.EditorAssetLibrary.save_asset(character, only_if_is_dirty=False):
                raise RuntimeError(f"could not save {character}")
            return {"character": character, "body": reference, "buildable": subsystem.can_build_meta_human(asset, False)}
        finally:
            if source_added:
                subsystem.remove_object_to_edit(source)
    finally:
        if added:
            subsystem.remove_object_to_edit(asset)


def _wardrobe_items(folder):
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    return [str(data.package_name) for data in registry.get_assets_by_path(folder, True)
            if str(data.asset_class_path.asset_name) == "MetaHumanWardrobeItem"]


def _package_map(file, destination, expected=None):
    pairs, found = mhpkg.read(file)
    if expected is not None and found != expected:
        raise RuntimeError(f"{file} is not the checked package (fingerprint {found}, expected {expected})")
    return {f"{destination}/{relative}": original for relative, original in pairs}, found


def _missing_assets(expected):
    return [path for path in expected if not unreal.EditorAssetLibrary.does_asset_exist(path)]


def _package_problems(mapping):
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    options = unreal.AssetRegistryDependencyOptions(include_soft_package_references=True, include_hard_package_references=True)
    hard_only = unreal.AssetRegistryDependencyOptions(include_soft_package_references=False, include_hard_package_references=True)
    missing = _missing_assets(mapping)
    dependencies = {path: registry.get_dependencies(path, options) for path in mapping if path not in missing}
    hard = {str(name).lower() for path in dependencies for name in registry.get_dependencies(path, hard_only) or []}
    moved = {source.lower() for path, source in mapping.items() if source.lower() != path.lower()}
    found = {str(name).lower(): str(name) for names in dependencies.values() if names for name in names}
    lowered = {path: {str(name).lower() for name in names} for path, names in dependencies.items() if names}
    errors = {"missing assets": missing,
              "assets the registry does not know": [path for path, names in dependencies.items() if names is None],
              "references to original package paths": sorted(found[key] for key in found.keys() & moved)}
    dangling = {name: {"kind": "hard" if key in hard else "soft", "from": sorted(path for path, names in lowered.items() if key in names)}
                for key, name in sorted(found.items()) if key not in moved and not key.startswith("/script/")
                and not registry.get_assets_by_package_name(name)}
    return errors, dangling


def _describe(problems):
    return "; ".join(f"{len(paths)} {kind} (first: {paths[:3]})" for kind, paths in problems.items() if paths)


async def verify_package(file, destination, wardrobe_items=(), expected=None, allowed_missing=()):
    mapping, _ = _package_map(file, destination, expected)
    targets = {path.lower() for path in mapping}
    present = {path.lower() for path in _wardrobe_items(destination)}
    required = [f"{destination}/{item}" for item in wardrobe_items]
    allowed = {path.lower() for path in allowed_missing}
    errors, dangling = _package_problems(mapping)
    found = {**errors,
             "references to packages that neither the package nor the project has":
                 [f"{name} ({info['kind']} from {info['from']})" for name, info in dangling.items() if name.lower() not in allowed],
             "required paths missing from the package": [path for path in required if path.lower() not in targets],
             "required paths that are not wardrobe items": [path for path in required if path.lower() not in present]}
    problems = _describe(found) if mapping else "the package lists no assets"
    if problems:
        raise RuntimeError(f"{destination} does not match {file}: {problems}")
    return {"destination": destination, "assets": len(mapping),
            "allowed missing references": {name: info for name, info in dangling.items() if name.lower() in allowed}}


async def import_package(file, destination, force=False, expected=None):
    mapping, found = _package_map(file, destination, expected)
    if not mapping:
        raise ValueError(f"{file} holds no assets")
    if not force and not _describe(_package_problems(mapping)[0]):
        return {"destination": destination, "assets": len(mapping), "wardrobe_items": _wardrobe_items(destination), "skipped": True}
    damaged = mhpkg.damaged(file, found)
    if damaged:
        raise RuntimeError(f"{file} is damaged (first bad entry {damaged}), nothing was imported")
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", file)
    task.set_editor_property("destination_path", destination)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", True)
    known = len(await _log_lines(IMPORT_PROBLEMS))
    started = time.time()
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    logged = (await _log_lines(IMPORT_PROBLEMS))[known:]
    imported = list(task.get_editor_property("imported_object_paths") or [])
    missing = _missing_assets(mapping)
    if logged or not imported or missing or not _wardrobe_items(destination):
        raise RuntimeError(f"{file} into {destination}: {len(logged)} import or save errors (first: {logged[:3]}), "
                           f"{len(imported)} objects reported imported by the engine, "
                           f"{len(missing)} of {len(mapping)} assets missing (first: {missing[:3]}), see LogMetaHumanSDK")
    return {"destination": destination, "assets": len(mapping), "wardrobe_items": _wardrobe_items(destination),
            "seconds": round(time.time() - started, 1), "next": "restart the editor, then run verify_package"}


def _wear(collection, slot, path):
    item = unreal.load_asset(path)
    if not isinstance(item, unreal.MetaHumanWardrobeItem):
        raise ValueError(f"no MetaHuman wardrobe item at {path}")
    known = [key for key in collection.get_item_keys_for_wardrobe_item(item) if str(collection.get_item_slot_name(key)) == slot]
    if known:
        return known[0]
    key = collection.try_add_item_from_wardrobe_item(slot, item)
    if key is None:
        raise RuntimeError(f"could not add {path} to the {slot} slot")
    return key


async def dress(character, slots):
    asset, subsystem, added = _open(character)
    try:
        collection = asset.get_editor_property("internal_collection")
        instance = collection.get_default_instance()
        for slot, value in slots.items():
            if isinstance(value, str):
                instance.set_single_slot_selection(slot, _wear(collection, slot, value) if value else unreal.MetaHumanPaletteItemKey())
                continue
            instance.set_single_slot_selection(slot, unreal.MetaHumanPaletteItemKey())
            for path in value:
                selection = unreal.MetaHumanPipelineSlotSelection(slot_name=slot, selected_item=_wear(collection, slot, path))
                if not instance.try_add_slot_selection(selection):
                    raise RuntimeError(f"could not wear {path} in the {slot} slot")
        if not unreal.EditorAssetLibrary.save_asset(character, only_if_is_dirty=False):
            raise RuntimeError(f"could not save {character}")
        names = [str(s.get_editor_property("slot_name")) for s in instance.get_slot_selections()]
        return {"character": character, "slots": {name: names.count(name) for name in sorted(set(names))}}
    finally:
        if added:
            subsystem.remove_object_to_edit(asset)


def _linear(value):
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
        raise ValueError(f"colors are #RRGGBB in sRGB, got {value!r}")
    channels = [int(value[index:index + 2], 16) / 255 for index in (1, 3, 5)]
    return unreal.LinearColor(*[c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels], 1.0)


def _setter(material, parameter, value):
    library = unreal.MaterialEditingLibrary
    if isinstance(value, str) and parameter in {str(n) for n in library.get_vector_parameter_names(material)}:
        color = _linear(value)
        return lambda: library.set_material_instance_vector_parameter_value(material, parameter, color)
    if (isinstance(value, (int, float)) and not isinstance(value, bool)
            and parameter in {str(n) for n in library.get_scalar_parameter_names(material)}):
        number = float(value)
        if not math.isfinite(number) or abs(number) > FLOAT32_MAX:
            raise ValueError(f"{material.get_path_name()} parameter {parameter!r} needs a finite 32-bit float, got {value!r}")
        return lambda: library.set_material_instance_scalar_parameter_value(material, parameter, number)
    kind = "vector" if isinstance(value, str) else "scalar"
    raise ValueError(f"{material.get_path_name()} has no {kind} parameter {parameter!r} for {value!r}")


def _item_materials(instances, item_path):
    item_folder, _, item = item_path.rpartition("/")
    materials = []
    for data in instances:
        if not str(data.asset_name).startswith(f"MI_{item}_"):
            continue
        material = data.get_asset()
        parent = material.get_editor_property("parent")
        if parent and parent.get_path_name().startswith(f"{item_folder}/"):
            materials.append(material)
    return materials


async def paint(blueprint, items):
    folder = f"{blueprint.rsplit('/', 1)[0]}/Clothing"
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    registry.scan_paths_synchronous([folder], True)
    instances = [data for data in registry.get_assets_by_path(folder, True)
                 if str(data.asset_class_path.asset_name) == "MaterialInstanceConstant"]
    painted, setters = {}, []
    for item_path, values in items.items():
        materials = _item_materials(instances, item_path)
        if not materials:
            raise ValueError(f"no material instance of {item_path} in {folder}")
        setters.extend(_setter(material, parameter, value) for material in materials for parameter, value in values.items())
        painted[item_path.rpartition("/")[2]] = materials
    for setter in setters:
        setter()
    for material in {material.get_path_name(): material for materials in painted.values() for material in materials}.values():
        unreal.MaterialEditingLibrary.update_material_instance(material)
        if not unreal.EditorAssetLibrary.save_loaded_asset(material, only_if_is_dirty=False):
            raise RuntimeError(f"could not save {material.get_path_name()}")
    return {"blueprint": blueprint, "painted": {item: sorted(m.get_name() for m in materials) for item, materials in painted.items()}}
