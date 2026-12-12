import unreal


def _value(value):
    if isinstance(value, list):
        return [_value(item) for item in value]
    if not isinstance(value, str) or not value.startswith("/"):
        return value
    loaded = unreal.load_object(None, value)
    if loaded is None:
        raise ValueError(f"cannot load {value}")
    return loaded.generated_class() if isinstance(loaded, unreal.Blueprint) else loaded


def _defaults(asset):
    return unreal.get_default_object(asset.generated_class())


async def get_defaults(blueprint, names):
    names = [names] if isinstance(names, str) else names
    defaults = _defaults(unreal.load_asset(blueprint))
    return {name: defaults.get_editor_property(name) for name in names}


async def set_defaults(blueprint, values):
    asset = unreal.load_asset(blueprint)
    defaults = _defaults(asset)
    asset.modify()
    defaults.modify()
    for name, value in values.items():
        defaults.set_editor_property(name, _value(value))
    unreal.BlueprintEditorLibrary.compile_blueprint(asset)
    if not unreal.EditorAssetLibrary.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"could not save {blueprint}")
    return await get_defaults(blueprint, list(values))
