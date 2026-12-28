"""Check that data/builds.json only names content that exists in data/game.json.

Usage: python3 scripts/check_builds.py
"""
import json
import sys
from pathlib import Path

from characters import CHARACTERS

DATA_FOLDER = Path(__file__).resolve().parent.parent / "data"
OTHER_STATS = {"Curse", "Knockback", "Evolution", "Weapon Range"}


def check(data, builds):
    """Return the list of problems found."""
    characters = {c["name"]: c for c in data["characters"]}
    weapons = {w["name"]: w for w in data["weapons"]}
    items = {i["name"] for i in data["items"]}
    upgrades = {u["stat"] for u in data["upgrades"]}
    problems = []
    for entry in builds["characters"]:
        name = entry["character"]
        if name not in characters:
            problems.append(f"{name}: unknown character")
            continue
        slots = CHARACTERS[name].get("weapons", 6)
        slots = max(slots) if isinstance(slots, tuple) else slots
        for part in ("builds", "withoutExpansions"):
            listed = entry.get(part, [])
            if len(listed) not in ((2, 3) if part in entry or part == "builds" else (0,)):
                problems.append(f"{name}: {len(listed)} builds in {part}")
            if any(max((b["phases"][i]["strength"] for b in listed), default=100) != 100 for i in range(3)):
                problems.append(f"{name}: a phase of {part} has no strongest build")
            if listed and [b["strength"] for b in listed] != sorted((b["strength"] for b in listed), reverse=True):
                problems.append(f"{name}: {part} is not sorted by strength")
            if part == "withoutExpansions" and any(b["requires"] for b in listed):
                problems.append(f"{name}: {part} needs an expansion")
        if any(b["requires"] for b in entry["builds"]) and "withoutExpansions" not in entry:
            problems.append(f"{name}: no builds without the expansions")
        for build in entry["builds"] + entry.get("withoutExpansions", []):
            where = f"{name} / {build['name']}"
            total = sum(w["count"] for w in build["weapons"])
            if total != slots:
                problems.append(f"{where}: {total} weapons instead of {slots}")
            if slots and build["start"] not in characters[name]["startingWeapons"]:
                problems.append(f"{where}: {build['start']} is not a starting weapon")
            for weapon in [w["name"] for w in build["weapons"]] + build.get("lateWeapons", []):
                if weapon not in weapons:
                    problems.append(f"{where}: unknown weapon {weapon}")
                    continue
                needed = weapons[weapon]["set"]
                if needed not in ("base", characters[name]["set"], *build["requires"]):
                    problems.append(f"{where}: {weapon} needs {needed}")
            for item in build["items"]["core"] + build["items"]["good"] + build["items"]["favored"] + build["avoidItems"]:
                if item not in items:
                    problems.append(f"{where}: unknown item {item}")
            for stat in build["upgrades"] + build["avoidStats"]:
                if stat not in upgrades:
                    problems.append(f"{where}: unknown upgrade {stat}")
            for stat in build["targets"]:
                if stat not in upgrades | OTHER_STATS:
                    problems.append(f"{where}: unknown stat {stat}")
            if len(build["phases"]) != 3:
                problems.append(f"{where}: {len(build['phases'])} phases instead of 3")
            for part in ("why", "upgrades", "targets"):
                if not build[part]:
                    problems.append(f"{where}: {part} is empty")
    return problems


if __name__ == "__main__":
    found = check(*(json.loads((DATA_FOLDER / f).read_text(encoding="utf-8")) for f in ("game.json", "builds.json")))
    print("\n".join(found) or "builds.json is valid")
    sys.exit(bool(found))
