#!/usr/bin/env python3
import posixpath
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = "SKILL.md"
SKILL_LIMIT = 6000
FILE_LIMIT = 5000
LINE_LIMIT = 600
DOC = re.compile(r"(references|internals)/[^/]+\.md")
CODE = re.compile(r"^(```|~~~)[\s\S]*?^\1|(?<!`)(`+)(?!`)[^\n]*?(?<!`)\2(?!`)", re.M)
LINK = re.compile(r"\]\(([^)#:\s]+\.md)(?:#[^)\s]*)?\)")


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, check=True).stdout


def links(name, data):
    folder = posixpath.dirname(name)
    return {posixpath.normpath(posixpath.join(folder, link))
            for link in LINK.findall(CODE.sub("", data.decode("utf-8")))}


def problems():
    tree = git("write-tree").decode("utf-8").strip()
    staged = set(git("ls-tree", "-r", "-z", "--name-only", tree).decode("utf-8").split("\0")) - {""}
    names = [SKILL, *sorted(name for name in staged if DOC.fullmatch(name))]
    files = {name: git("show", f"{tree}:{name}") for name in names}
    indexed = links(SKILL, files[SKILL])
    for name, data in files.items():
        limit = SKILL_LIMIT if name == SKILL else FILE_LIMIT
        if len(data) > limit:
            yield f"{name}: {len(data)} bytes, limit {limit}"
        for number, line in enumerate(data.splitlines(), 1):
            if len(line) > LINE_LIMIT:
                yield f"{name}:{number}: {len(line)} bytes, limit {LINE_LIMIT}"
        for target in sorted(links(name, data) - staged):
            yield f"{name}: broken link {target}"
        if name != SKILL and name not in indexed:
            yield f"{name}: not linked from SKILL.md"


def main():
    found = list(problems())
    print("\n".join(found) if found else "staged docs within budget")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
