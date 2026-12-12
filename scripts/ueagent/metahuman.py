import time

import unreal


def _open(character_path):
    character = unreal.load_asset(character_path)
    if not isinstance(character, unreal.MetaHumanCharacter):
        raise ValueError(f"no MetaHuman character at {character_path}")
    subsystem = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
    if not subsystem.is_object_added_for_editing(character):
        subsystem.try_add_object_to_edit(character)
    return character, subsystem


def _buildable(character, subsystem):
    if not subsystem.can_build_meta_human(character, True):
        raise RuntimeError(f"{character.get_name()} cannot be built yet, the reason is in the editor log (LogMetaHumanCharacterEditor)")


async def from_preset(preset, character, rig_type="JOINTS_ONLY"):
    library = unreal.EditorAssetLibrary
    if not library.does_asset_exist(character) and library.duplicate_asset(preset, character) is None:
        raise ValueError(f"could not copy {preset} to {character}")
    asset, subsystem = _open(character)
    started = time.time()
    if not subsystem.can_build_meta_human(asset, False):
        subsystem.request_auto_rigging(asset, unreal.MetaHumanCharacterAutoRiggingRequestParams(
            rig_type=getattr(unreal.MetaHumanRigType, rig_type), report_progress=False, blocking=True))
        subsystem.request_texture_sources(asset, unreal.MetaHumanCharacterTextureRequestParams(report_progress=False, blocking=True))
    _buildable(asset, subsystem)
    if not library.save_asset(character, only_if_is_dirty=False):
        raise RuntimeError(f"could not save {character}")
    return {"character": character, "seconds": round(time.time() - started, 1)}


async def build(character, folder, name, pipeline="OPTIMIZED", quality="MEDIUM", common_folder=""):
    asset, subsystem = _open(character)
    _buildable(asset, subsystem)
    started = time.time()
    subsystem.build_meta_human(asset, unreal.MetaHumanCharacterEditorBuildParameters(
        pipeline_type=getattr(unreal.MetaHumanDefaultPipelineType, pipeline),
        pipeline_quality=getattr(unreal.MetaHumanQualityLevel, quality),
        absolute_build_path=folder, name_override=name, common_folder_path=common_folder))
    output = f"{folder}/{name}"
    unreal.EditorAssetLibrary.save_directory(output, only_if_is_dirty=False, recursive=True)
    assets = unreal.AssetRegistryHelpers.get_asset_registry().get_assets_by_path(output, True)
    blueprints = [str(data.package_name) for data in assets if str(data.asset_class_path.asset_name) == "Blueprint"]
    return {"blueprints": blueprints, "assets": len(assets), "seconds": round(time.time() - started, 1)}
