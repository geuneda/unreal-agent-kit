import asyncio
import base64
import math
import os
import re
import time

import unreal

SCENE_CAPTURE = "SceneCaptureToolset.SceneCaptureToolset."


async def call_tool(name, **_arguments):
    raise RuntimeError(f"call_tool({name}) is only available when called through `ue run`")


def _instance(world):
    match = re.search(r"UEDPIE_(\d+)_", world.get_path_name())
    return int(match.group(1)) if match else -1


def _worlds():
    return sorted(unreal.EditorLevelLibrary.get_pie_worlds(True), key=_instance)


def _world(index):
    for world in _worlds():
        if _instance(world) == index:
            return world
    raise ValueError(f"no PIE world {index}, running: {[_instance(w) for w in _worlds()]}")


def _vector(value):
    return [round(value.x, 1), round(value.y, 1), round(value.z, 1)]


def _player_id(pawn):
    state = pawn.get_editor_property("player_state") if pawn else None
    return state.get_editor_property("player_id") if state else None


def _pawns(world):
    return [pawn for pawn in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.Pawn)
            if not isinstance(pawn, unreal.SpectatorPawn)]


def _describe(pawn):
    children = [component.get_editor_property("child_actor")
                for component in pawn.get_components_by_class(unreal.ChildActorComponent)]
    role = pawn.get_local_role()
    return {
        "name": pawn.get_name(),
        "class": pawn.get_class().get_name(),
        "player_id": _player_id(pawn),
        "role": getattr(role, "name", str(role)),
        "local": pawn.is_locally_controlled(),
        "location": _vector(pawn.get_actor_location()),
        "yaw": round(pawn.get_actor_rotation().yaw, 1),
        "speed": round(pawn.get_velocity().length(), 1),
        "child_actors": [child.get_class().get_name() for child in children if child],
    }


def _positions(player_id):
    if player_id is None:
        raise ValueError("the pawn has no replicated PlayerState yet")
    return {_instance(world): pawn.get_actor_location()
            for world in _worlds() for pawn in _pawns(world) if _player_id(pawn) == player_id}


def _ready(players, expected_worlds):
    worlds = _worlds()
    return len(worlds) >= expected_worlds and all(
        sum(1 for pawn in _pawns(world) if _player_id(pawn) is not None) >= players for world in worlds)


def _input_action(name):
    if name.startswith("/"):
        return unreal.load_asset(name)
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    found = [data for data in registry.get_assets_by_class(unreal.TopLevelAssetPath("/Script/EnhancedInput", "InputAction"))
             if str(data.asset_name) == name]
    if len(found) != 1:
        raise ValueError(f"input action {name}: {len(found)} matches, pass the full asset path")
    return found[0].get_asset()


async def _until(predicate, timeout, interval=0.25):
    end = time.time() + timeout
    while not predicate():
        if time.time() > end:
            raise TimeoutError(f"not ready after {timeout} s")
        await asyncio.sleep(interval)


async def _end_play():
    level_editor = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if level_editor.is_in_play_in_editor():
        level_editor.editor_request_end_play()
        await _until(lambda: not level_editor.is_in_play_in_editor(), 30.0)


def _open_level(path):
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    if world and path in (world.get_outermost().get_name(), world.get_path_name()):
        return
    policy = unreal.LevelEditorUnsavedChangesPolicy.FAIL
    if not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(path, unsaved_changes_policy=policy):
        raise ValueError(f"cannot open {path}: unsaved level changes or a bad path, see the editor log")


async def start(clients=2, net_mode="PIE_CLIENT", timeout=120.0, level=None, pawns=True):
    if level is not None and (not isinstance(level, str) or not level.strip()):
        raise ValueError("level must be a level path like /Game/Maps/Name")
    await _end_play()
    if level is not None:
        _open_level(level.strip())
    settings = unreal.get_default_object(unreal.LevelEditorPlaySettings)
    settings.set_editor_property("play_net_mode", getattr(unreal.PlayNetMode, net_mode))
    settings.set_editor_property("play_number_of_clients", clients)
    settings.set_editor_property("run_under_one_process", True)
    await call_tool("EditorToolset.EditorAppToolset.StartPIE", options={"playMode": "PlayMode_InViewPort"})
    expected = clients + (1 if net_mode == "PIE_CLIENT" else 0)
    await _until(lambda: _ready(clients, expected) if pawns else len(_worlds()) == expected, timeout)
    return await state()


async def stop():
    await _end_play()
    return {"running": False}


async def state():
    return {"worlds": [{"world": _instance(world),
                        "server": unreal.GameplayStatics.get_game_mode(world) is not None,
                        "pawns": [_describe(pawn) for pawn in _pawns(world)]} for world in _worlds()]}


def _missing(locations, worlds):
    return sorted(set(worlds) - set(locations))


def _server_players():
    for world in _worlds():
        if unreal.GameplayStatics.get_game_mode(world) is not None:
            return {state.get_editor_property("player_id")
                    for state in unreal.GameplayStatics.get_game_state(world).get_editor_property("player_array")
                    if not state.get_editor_property("is_spectator")}
    return set()


async def sync():
    worlds = [_instance(world) for world in _worlds()]
    by_player = {player_id: {} for player_id in _server_players()}
    for world in _worlds():
        for pawn in _pawns(world):
            if _player_id(pawn) is not None:
                by_player.setdefault(_player_id(pawn), {})[_instance(world)] = pawn.get_actor_location()
    if not by_player:
        raise ValueError(f"no players in PIE worlds {worlds}")
    missing = {player_id: _missing(locations, worlds) for player_id, locations in by_player.items() if _missing(locations, worlds)}
    if missing:
        raise ValueError(f"players missing from PIE worlds (left, respawning or not net relevant): {missing}, worlds {worlds}")
    players = []
    for player_id, locations in sorted(by_player.items()):
        reference = locations[worlds[0]]
        players.append({"player_id": player_id, "worlds": sorted(locations),
                        "max_diff_cm": round(max((location - reference).length() for location in locations.values()), 1)})
    return {"max_diff_cm": max((player["max_diff_cm"] for player in players), default=0.0), "players": players}


async def props(names, world=None):
    names = [names] if isinstance(names, str) else names
    worlds = [_world(world)] if world is not None else _worlds()
    return [{"world": _instance(target), "player_id": _player_id(pawn), **{name: pawn.get_editor_property(name) for name in names}}
            for target in worlds for pawn in _pawns(target)]


async def press(action=None, key=None, value=1.0, seconds=0.5, world=1, settle=1.0):
    if (action is None) == (key is None):
        raise ValueError("pass action or key")
    target = _world(world)
    axes = ([float(v) for v in value] if isinstance(value, (list, tuple)) else [float(value)]) + [0.0, 0.0, 0.0]
    source = {"action": {"refPath": _input_action(action).get_path_name()}} if action is not None else {"key": {"keyName": key}}
    entry = {**source, "value": {"x": axes[0], "y": axes[1], "z": axes[2]}}
    player_id = _player_id(unreal.GameplayStatics.get_player_pawn(target, 0))
    worlds = [_instance(pie_world) for pie_world in _worlds()]
    before = _positions(player_id)
    if _missing(before, worlds):
        raise ValueError(f"player {player_id} missing from PIE worlds {_missing(before, worlds)}, no input sent")
    await call_tool("InputToolset.InputToolset.ApplyInput", request={
        "entries": [entry], "durationSeconds": seconds, "world": {"refPath": target.get_path_name()}})
    await asyncio.sleep(settle)
    after = _positions(player_id)
    moved = {str(index): round((after[index] - before[index]).length(), 1) for index in after if index in before}
    if _missing(after, worlds):
        raise ValueError(f"player {player_id} missing from PIE worlds {_missing(after, worlds)} after the input, moved_cm {moved}")
    return {"input": action or key, "world": world, "player_id": player_id, "seconds": seconds, "moved_cm": moved}


def _bone_world(mesh, bone):
    leader = mesh.get_editor_property("leader_pose_component")
    if mesh.get_bone_index(bone) < 0 or (leader and leader.get_bone_index(bone) < 0):
        return None
    return mesh.transform_from_bone_space(bone, unreal.Vector(), unreal.Rotator())


async def bones(bone, world=1, player_id=None):
    rows = []
    for pawn in _pawns(_world(world)):
        if player_id is not None and _player_id(pawn) != player_id:
            continue
        owners = [pawn] + [component.get_editor_property("child_actor")
                           for component in pawn.get_components_by_class(unreal.ChildActorComponent)]
        for owner in [actor for actor in owners if actor]:
            for mesh in owner.get_components_by_class(unreal.SkeletalMeshComponent):
                if mesh.get_bone_index(bone) < 0:
                    continue
                pose = _bone_world(mesh, bone)
                row = {"player_id": _player_id(pawn), "owner": owner.get_class().get_name(),
                       "component": mesh.get_name(), "location": _vector(pose[0]) if pose else None}
                rows.append(row if pose else {**row, "reason": "the leader pose mesh has no such bone"})
    return rows


async def console(command, world=1):
    unreal.SystemLibrary.execute_console_command(_world(world), command)
    return {"world": world, "command": command}


async def capture(name, world=1, timeout=20.0):
    folder = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Agent")
    files = [os.path.join(folder, f"{name}.png"), os.path.join(folder, f"{name}.json")]
    started = time.time()
    unreal.SystemLibrary.execute_console_command(_world(world), f"Agent.Capture {name}")
    await _until(lambda: all(os.path.exists(path) and os.path.getmtime(path) >= started for path in files), timeout)
    return {"png": files[0]}


def _facing_yaw(pawn):
    mesh = pawn.get_editor_property("mesh") if isinstance(pawn, unreal.Character) else None
    pose = _bone_world(mesh, "root") if mesh else None
    if pose is None:
        return pawn.get_actor_rotation().yaw
    right = unreal.MathLibrary.get_right_vector(pose[1])
    return math.degrees(math.atan2(right.y, right.x))


async def shot(name, player_id, world=1, distance=300.0, angle=0.0, up=20.0, fov=40.0, size=1024, mode="FinalImage"):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", name):
        raise ValueError(f"capture name {name!r} may only use letters, digits, '_', '.' and '-'")
    target = _world(world)
    pawn = next((pawn for pawn in _pawns(target) if _player_id(pawn) == player_id), None)
    if pawn is None:
        raise ValueError(f"no pawn for player {player_id} in PIE world {world}")
    center = pawn.get_actor_location()
    radians = math.radians(_facing_yaw(pawn) + angle)
    eye = unreal.Vector(center.x + math.cos(radians) * distance, center.y + math.sin(radians) * distance, center.z + up)
    look = unreal.MathLibrary.find_look_at_rotation(eye, center)
    result = await call_tool(SCENE_CAPTURE + "Capture", world={"refPath": target.get_path_name()}, mode=mode,
                             camera={"location": {"x": eye.x, "y": eye.y, "z": eye.z},
                                     "rotation": {"pitch": look.pitch, "yaw": look.yaw, "roll": 0.0},
                                     "projectionMode": "Perspective", "fOV": fov},
                             options={"width": size, "height": size})
    data = (result.get("image") or {}).get("data")
    if not data:
        raise RuntimeError(f"capture failed: {result.get('warnings')}")
    path = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Agent", f"{name}.png")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as file:
        file.write(base64.b64decode(data))
    return {"png": path, "warnings": result.get("warnings", [])}


async def record_start(world=1, max_seconds=60, max_resolution=1280, frame_rate=30):
    recording = await call_tool(SCENE_CAPTURE + "StartViewportRecording", options={
        "source": "GameViewport", "world": {"refPath": _world(world).get_path_name()},
        "maxResolution": max_resolution, "frameRate": frame_rate, "maxDurationSeconds": max_seconds})
    return {"recording_id": recording["recordingId"]}


async def record_stop(recording_id):
    result = await call_tool(SCENE_CAPTURE + "StopViewportRecording", recordingId=recording_id)
    return {"mp4": result.get("filesystemPath"), "frames": result.get("frameCount")}
