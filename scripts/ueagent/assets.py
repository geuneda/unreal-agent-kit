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


def _component_template(asset, component):
    subsystem = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    library = unreal.SubobjectDataBlueprintFunctionLibrary
    for handle in subsystem.k2_gather_subobject_data_for_blueprint(asset):
        data = library.get_data(handle)
        template = library.get_associated_object(data)
        names = {str(library.get_variable_name(data)), template.get_name().removesuffix("_GEN_VARIABLE") if template else ""}
        if component in names:
            return template
    raise ValueError(f"no component {component} in {asset.get_path_name()}")


def _compile_and_save(asset, blueprint):
    if not unreal.BlueprintEditorLibrary.compile_blueprint(asset):
        raise RuntimeError(f"{blueprint} did not compile, nothing was saved")
    if not unreal.EditorAssetLibrary.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"could not save {blueprint}")


async def set_component_defaults(blueprint, component, values):
    asset = unreal.load_asset(blueprint)
    template = _component_template(asset, component)
    asset.modify()
    template.modify()
    for name, value in values.items():
        template.set_editor_property(name, _value(value))
    _compile_and_save(asset, blueprint)
    template = _component_template(unreal.load_asset(blueprint), component)
    return {name: template.get_editor_property(name) for name in values}


async def set_defaults(blueprint, values):
    asset = unreal.load_asset(blueprint)
    defaults = _defaults(asset)
    asset.modify()
    defaults.modify()
    for name, value in values.items():
        defaults.set_editor_property(name, _value(value))
    _compile_and_save(asset, blueprint)
    return await get_defaults(blueprint, list(values))
