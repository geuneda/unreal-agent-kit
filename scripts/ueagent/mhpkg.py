import hashlib
import json
import zipfile
from collections import Counter

WARDROBE_TYPES = ("OutfitClothing", "SkeletalClothing", "Groom")
QUALITY_LEVELS = ("Low", "Medium", "High", "Cinematic")
RESOLUTIONS = ("cardmeshtextureresolution", "volumemeshtextureresolution")
MAX_MEMBER_BYTES = 2**31 - 1


def _fields(value, where):
    if not isinstance(value, dict):
        raise ValueError(f"{where} is not a JSON object")
    lowered = {key.lower(): item for key, item in value.items()}
    if len(lowered) != len(value):
        raise ValueError(f"{where} has keys that differ only in case")
    return lowered


def _read(archive, members, name):
    return _fields(json.loads(archive.read(members[name.lower()])), name)


def _package_names(value):
    return isinstance(value, list) and bool(value) and all(isinstance(item, str) and item.startswith("/") for item in value)


def _redirects(value):
    return isinstance(value, dict) and all(isinstance(key, str) and isinstance(item, str) for key, item in value.items())


def _manifest(archive, members, prefix):
    where = f"{prefix}Manifest.json"
    manifest = _read(archive, members, where)
    details = _fields(manifest.get("details", {}), f"{where} details")
    name, levels = manifest.get("name"), details.get("platformsincluded", [])
    if (manifest.get("assettype") not in WARDROBE_TYPES or not isinstance(name, str) or "/" in name or "\\" in name
            or not _package_names(manifest.get("dependentpackages")) or not _redirects(manifest.get("packageredirects", {}))
            or not isinstance(manifest.get("assetdata", {}), dict)
            or not all(isinstance(details.get(key, {}), dict) for key in RESOLUTIONS)
            or not isinstance(levels, list) or not all(level in QUALITY_LEVELS for level in levels)):
        raise ValueError(f"{where} is not a wardrobe manifest the engine imports into the given folder "
                         f"(assetType {manifest.get('assettype')!r}, only {WARDROBE_TYPES})")
    return manifest


def _variant(archive, members, root):
    if not isinstance(root, str) or root in (".", "..") or root.startswith("~") or "/" in root or "\\" in root:
        raise ValueError(f"invalid variant folder {root!r}")
    prefix = f"{root}/" if root else ""
    manifest = _manifest(archive, members, prefix)
    redirects = manifest.get("packageredirects", {})
    lowered = {key.lower(): item for key, item in redirects.items()}
    if len({(key.lower(), item.lower()) for key, item in redirects.items()}) != len(lowered):
        raise ValueError(f"{prefix}Manifest.json has packageRedirects keys that differ only in case")
    listing = _read(archive, members, f"{prefix}FileList.json")
    paths = [_fields(entry, f"{prefix}FileList.json entry")["path"] for entry in listing["files"]]
    unsafe = [path for path in paths if path.startswith("~") or "\\" in path or ":" in path
              or any(part in ("", ".", "..") for part in path.split("/")) or not path.endswith(".uasset")]
    absent = [path for path in paths if f"{prefix}{path}".lower() not in members]
    empty = [path for path in paths if path not in absent and archive.getinfo(members[f"{prefix}{path}".lower()]).file_size == 0]
    if not paths or unsafe or absent or empty:
        raise ValueError(f"variant {root!r} lists {len(paths)} files, unsafe {unsafe[:3]}, not in the archive {absent[:3]}, "
                         f"empty {empty[:3]}")
    source = manifest["dependentpackages"][0].rsplit("/", 1)[0]
    relatives = [path.removesuffix(".uasset") for path in paths if path.endswith(".uasset")]
    consumed = {f"{prefix}Manifest.json", f"{prefix}FileList.json", *(f"{prefix}{path}" for path in paths)}
    pairs = [(relative, lowered.get(relative.lower(), f"{source}/{relative}")) for relative in relatives]
    return pairs, consumed, {path.lower() for path in paths}


def _assets(archive, file):
    names = archive.namelist()
    members = {name.lower(): name for name in names}
    if len(members) != len(names):
        raise ValueError(f"{file} has entries whose names differ only in case or repeat")
    too_large = [(info.filename, info.file_size) for info in archive.infolist() if info.file_size > MAX_MEMBER_BYTES]
    if too_large:
        raise ValueError(f"{file} has entries the engine cannot read (larger than {MAX_MEMBER_BYTES} bytes): {too_large[:3]}")
    multiple = "archivecontents.json" in members
    roots = _read(archive, members, "ArchiveContents.json")["containedarchives"] if multiple else [""]
    if not isinstance(roots, list) or not roots or (multiple and "" in roots):
        raise ValueError(f"{file} lists no variants or an empty variant folder")
    variants = [_variant(archive, members, root) for root in roots]
    consumed = {name.lower() for _, names, _ in variants for name in names} | ({"archivecontents.json", "manifest.json"} if multiple else set())
    unused = sorted(name for name in names if name.lower() not in consumed)
    if unused:
        raise ValueError(f"{file} holds entries that no file list uses, the engine reports them after importing: {unused[:3]}")
    shared = sorted(path for path, count in Counter(path for _, _, targets in variants for path in targets).items() if count > 1)
    if shared:
        raise ValueError(f"{file} has variants that write the same path in the destination, each saved with its own redirects: {shared[:3]}")
    targets = {path for _, _, found in variants for path in found}
    nested = sorted(path for path in targets if any("/".join(path.split("/")[:end]) in targets for end in range(1, path.count("/") + 1)))
    if nested:
        raise ValueError(f"{file} lists files whose folders are other listed files: {nested[:3]}")
    return [pair for pairs, _, _ in variants for pair in pairs]


def _fingerprint(archive):
    entries = sorted((info.filename, info.CRC, info.file_size) for info in archive.infolist())
    return hashlib.sha256(json.dumps(entries).encode()).hexdigest()


def read(file):
    with zipfile.ZipFile(file) as archive:
        return _assets(archive, file), _fingerprint(archive)


def assets(file):
    return read(file)[0]


def fingerprint(file):
    with zipfile.ZipFile(file) as archive:
        return _fingerprint(archive)


def damaged(file, expected):
    with zipfile.ZipFile(file) as archive:
        if _fingerprint(archive) != expected:
            raise ValueError(f"{file} changed after it was checked")
        return archive.testzip()
