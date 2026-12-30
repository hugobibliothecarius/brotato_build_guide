"""Check that the two files of builds only name content that exists in data/game.json.

Usage: python3 scripts/check_builds.py
"""
import json
import sys
from pathlib import Path

import make_icons
from generate_builds import CHARACTERS, MODES, slot_count, use

DATA_FOLDER = Path(__file__).resolve().parent.parent / "data"
LEAST_ITEMS = 24   # in the shop grid of a build
# Test cases for item_rules.py: items that players expect. They are never added by hand. When one is missing, a rule needs a correction.
EXPECTED = {"Explorer": ("Boxing Glove", "Lemonade", "Metal Detector", "Pocket Factory", "Coupon", "Medal", "Wings", "Alien Tongue",
                         "Piggy Bank", "Baby Gecko"),
            "Soldier": ("Alien Tongue", "Baby Gecko"), "Engineer": ("Pencil",), "Farmer": ("Tractor",), "Entrepreneur": ("Tractor",)}
OTHER_STATS = {"Curse", "Knockback", "Evolution", "Weapon Range"}


def check(data, builds):
    """Return the list of problems found."""
    characters = {c["name"]: c for c in data["characters"]}
    weapons = {w["name"]: w for w in data["weapons"]}
    items = {i["name"]: i["tier"] for i in data["items"]}
    upgrades = {u["stat"] for u in data["upgrades"]}
    problems = []
    for entry in builds["characters"]:
        shown = {i["name"] for build in entry["builds"] for i in build["shop"] if build["mode"] == "danger-5"}
        if missing := [n for n in EXPECTED.get(entry["character"], ()) if shown and n not in shown]:
            problems.append(f"{entry['character']}: the rules of the items leave out {', '.join(missing)}")
        name = entry["character"]
        if name not in characters:
            problems.append(f"{name}: unknown character")
            continue
        slots = slot_count(CHARACTERS[name])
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
            if ("hold" in build) != ("free_slot_xp" in CHARACTERS[name]) or build.get("hold", {"count": 0})["count"] > slots:
                problems.append(f"{where}: the number of weapons to hold is wrong")
            counts = [c["count"] for c in build.get("change", [])]
            if counts and (counts != sorted(counts) or not 1 <= counts[-1] <= slots or len(build["lateWeapons"]) != 1):
                problems.append(f"{where}: the copies of the late weapon are wrong")
            for item in build["items"]["core"] + build["items"]["good"] + build["items"]["favored"] + build["items"].get("economy", []) + build["avoidItems"] + [i["name"] for i in build["shop"]]:
                if item not in items:
                    problems.append(f"{where}: unknown item {item}")
            shop = [entry["name"] for entry in build["shop"]]
            if len(shop) < LEAST_ITEMS or len(set(shop)) < len(shop) or set(shop) & set(build["avoidItems"]):
                problems.append(f"{where}: the shop grid has {len(shop)} items, or an item twice, or an item to avoid")
            for tier in "1234":
                if not any(items[n] == tier for n in shop if n in items):
                    problems.append(f"{where}: no item of tier {tier}")
            advised = build["items"]["core"] + build["items"]["good"]
            if twice := {n for n in advised if advised.count(n) > 1} | set(advised) & set(build["avoidItems"]):
                problems.append(f"{where}: listed twice, or advised and avoided: {', '.join(sorted(twice))}")
            banned = characters[name]["banned"]["items"]
            if refused := [n for n in advised + shop if n in banned]:
                problems.append(f"{where}: banned for the character: {', '.join(refused)}")
            for stat in build["upgrades"] + build["avoidStats"]:
                if stat not in upgrades:
                    problems.append(f"{where}: unknown upgrade {stat}")
            for stat in build["targets"]:
                if stat not in upgrades | OTHER_STATS:
                    problems.append(f"{where}: unknown stat {stat}")
            if len(build["phases"]) != 3:
                problems.append(f"{where}: {len(build['phases'])} phases instead of 3")
            for line in build["stats"]:
                total = line["character"] + line["weapons"] + line["upgrades"]
                if line["total"] != total and not (line["stat"] in ("Dodge", "Crit Chance") and line["total"] < total):
                    problems.append(f"{where}: the {line['stat']} breakdown does not add up")
            for part in ("why", "upgrades", "targets", "stats"):
                if not build[part]:
                    problems.append(f"{where}: {part} is empty")
    return problems


if __name__ == "__main__":
    game, failed = json.loads((DATA_FOLDER / "game.json").read_text(encoding="utf-8")), False
    for mode in MODES.values():
        use(mode.name)
        found = check(game, json.loads((DATA_FOLDER / mode.file).read_text(encoding="utf-8")))
        failed = failed or bool(found)
        print("\n".join(found) or f"{mode.file} is valid")
    icons = json.loads((DATA_FOLDER.parent / "assets" / "icons" / "icons.json").read_text(encoding="utf-8"))
    missing = [name for part, name in make_icons.shown() if name not in icons[part]]
    print(f"No icon, run make_icons.py: {', '.join(missing)}" if missing else "Every icon is there")
    sys.exit(failed or bool(missing))
