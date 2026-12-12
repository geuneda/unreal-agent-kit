import time

import unreal

METAHUMAN_ERRORS = r"(LogMetaHumanCharacterEditor|MetaHuman): Error:"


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


async def _errors():
    unreal.SystemLibrary.execute_console_command(None, "FLUSHLOG")
    return await call_tool("Engine.LogSubsystem.GetLogEntries", logCategory="", pattern=METAHUMAN_ERRORS,
                           maxEntries=0, logFilePath="", maxCharsPerEntry=300)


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
        subsystem.request_texture_sources(asset, unreal.MetaHumanCharacterTextureRequestParams(report_progress=False, blocking=True))
        await _fail_on_new_errors(known_errors, "texture download")
        textured = asset.get_editor_property("has_high_resolution_textures")
        if not fresh and textured and not subsystem.can_build_meta_human(asset, False):
            _rig(subsystem, asset, rig_type)
            await _fail_on_new_errors(known_errors, "auto-rigging")
        _buildable(asset, subsystem)
        if not library.save_asset(character, only_if_is_dirty=False):
            raise RuntimeError(f"could not save {character}")
        return {"character": character, "seconds": round(time.time() - started, 1)}
    finally:
        if added:
            subsystem.remove_object_to_edit(asset)


async def build(character, folder, name, pipeline="OPTIMIZED", quality="MEDIUM", common_folder=""):
    asset, subsystem, added = _open(character)
    try:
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
