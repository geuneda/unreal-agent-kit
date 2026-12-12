import time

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
SAVE_ON_COMPILE_LINE = r"\]SoC_\w+\s*$"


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


async def _save_on_compile():
    known = len(await _log_lines(SAVE_ON_COMPILE_LINE))
    unreal.SystemLibrary.execute_console_command(None, "GET BlueprintEditorSettings SaveOnCompile")
    lines = (await _log_lines(SAVE_ON_COMPILE_LINE))[known:]
    if not lines:
        raise RuntimeError("could not read Save on Compile from the editor, nothing was built")
    return lines[-1].rsplit("]", 1)[1].strip()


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


async def build(character, folder, name="", pipeline="OPTIMIZED", quality="MEDIUM", common_folder=""):
    save_on_compile = await _save_on_compile()
    if save_on_compile != "SoC_Never":
        raise RuntimeError(f"Save on Compile is {save_on_compile}, so the engine would save the generated blueprint before it is checked. "
                           "Set Editor Preferences > Blueprint Editor > Compiler > Save on Compile to Never and build again")
    asset, subsystem, added = _open(character)
    try:
        name = name or asset.get_name()
        missing = _missing_textures(asset)
        if missing:
            raise RuntimeError(f"{character} is missing texture sources {missing}, run from_preset with resume=true")
        _buildable(asset, subsystem)
        known_errors = len(await _errors())
        started = time.time()
        subsystem.build_meta_human(asset, unreal.MetaHumanCharacterEditorBuildParameters(
            pipeline_type=getattr(unreal.MetaHumanDefaultPipelineType, pipeline),
            pipeline_quality=getattr(unreal.MetaHumanQualityLevel, quality),
            absolute_build_path=folder, name_override=name, common_folder_path=common_folder))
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
