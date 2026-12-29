"""Check that the two files of builds only name content that exists in data/game.json.

Usage: python3 scripts/check_builds.py
"""
import json
import sys
from pathlib import Path

from generate_builds import ALSO_SHOWN, ALWAYS_SHOWN, CHARACTERS, MODES, SHOP_ITEMS, slot_count, use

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
            for item in build["items"]["core"] + build["items"]["good"] + build["items"]["favored"] + build["items"].get("economy", []) + build["avoidItems"] + [i["name"] for i in build["helpful"] + build["shop"]]:
                if item not in items:
                    problems.append(f"{where}: unknown item {item}")
            shop = [entry["name"] for entry in build["shop"]]
            if len(shop) < SHOP_ITEMS or len(set(shop)) < len(shop) or set(shop) & set(build["avoidItems"]):
                problems.append(f"{where}: the shop grid has {len(shop)} items, or an item twice, or an item to avoid")
            if not set(ALWAYS_SHOWN.get(name, ())) <= set(shop[:SHOP_ITEMS]) and build["mode"] == "danger-5":
                problems.append(f"{where}: an item that the page always shows is missing")
            if not set(ALSO_SHOWN.get(name, ())) <= set(shop[:SHOP_ITEMS]):
                problems.append(f"{where}: an item chosen by hand is missing")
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
    sys.exit(failed)
