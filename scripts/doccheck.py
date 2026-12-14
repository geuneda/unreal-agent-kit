#!/usr/bin/env python3
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "SKILL.md"
SKILL_LIMIT = 6000
FILE_LIMIT = 5000
LINE_LIMIT = 600
LINK = re.compile(r"\]\(([^)#:\s]+\.md)\)")


def problems():
    docs = sorted([*ROOT.glob("references/*.md"), *ROOT.glob("internals/*.md")])
    skill_text = SKILL.read_text(encoding="utf-8")
    for path in [SKILL, *docs]:
        name = path.relative_to(ROOT).as_posix()
        data = path.read_bytes()
        limit = SKILL_LIMIT if path == SKILL else FILE_LIMIT
        if len(data) > limit:
            yield f"{name}: {len(data)} bytes, limit {limit}"
        for number, line in enumerate(data.splitlines(), 1):
            if len(line) > LINE_LIMIT:
                yield f"{name}:{number}: {len(line)} bytes, limit {LINE_LIMIT}"
        for link in LINK.findall(data.decode("utf-8")):
            if not (path.parent / link).is_file():
                yield f"{name}: broken link {link}"
        if path != SKILL and f"]({name})" not in skill_text:
            yield f"{name}: not linked from SKILL.md"


def main():
    found = list(problems())
    print("\n".join(found) if found else "docs within budget")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
