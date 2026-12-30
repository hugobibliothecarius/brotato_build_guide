"""Gather the icons that the page shows into one small image: assets/icons/icons.webp and icons.json.

Usage: python3 scripts/make_icons.py path/to/press_kit

The input folder is a copy of the Blobfish Games press kit, with the same subfolders. Its
subfolder "wiki" holds the images of the Brotato Wiki for the items that the press kit does not have. Only the icons of
the characters, of the items that the shop sells and of what the two files of builds name are kept, reduced to the size of the page.
The original images stay out of the repository. The page also works without the icons folder.
This script needs Pillow. Run it after generate_builds.py.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CELL = 64       # pixels of an icon, shown at 28 to 60 so that it stays sharp on dense screens
COLUMNS = 16
FOLDERS = {
    "characters": ("character_appearances", "dlc_1/character_appearances", "dlc_2/character_appearances"),
    "weapons": ("weapons", "dlc_1/weapons", "dlc_2/weapons"),
    "items": ("items", "dlc_1/items", "dlc_2/items", "dlc_2/neutrals_and_structures", "wiki")}
# Files whose name differs from the name shown in the game.
FILES = {
    "Quarterstaff": "fighting_stick", "Flaming Brass Knuckles": "flaming_knuckles", "Thief Dagger": "dagger",
    "Hiking Pole": "hiking_stick", "Gatling Laser": "laser_gatling", "Laser Gun": "laser_pistol",
    "Railgun": "railed_gun", "Sniper Gun": "sniper", "Plasma Sledge": "plasma_sledgehammer", "Bonk Dog": "meleedog_bowl", "Broken Hourglass": "hourglass_broken",
    "Regeneration Potion": "potion", "Resting Goldfish": "goldfish_used", "Will-o'-Wisp": "will_o_the_wisp",
    "Blazemander": "elemental_pet_egg", "Bot-O-Mine": "engineering_pet_remote", "Broken Mirror": "mirror_broken",
    "Catling Gun": "range_pet_box", "Doc Moth": "heal_booster_flower", "Explosive Turret": "rocket_turret",
    "Gobbler's Hat": "hat_evil", "Incendiary Turret": "flame_turret", "Jellyshield": "flying_pet_egg",
    "Lootworm": "egg_material_catcher", "Medical Turret": "healing_turret", "Ratzilla": "ratzilla_pet",
    "Scapegoat": "aggro_balofhay", "Builder's Turret": "builder_turret_0",
    "Alien Worm": "living_booger", "Eyes Surgery": "eye_surgery", "Hungry Hungry Dinosaur": "hungry_hungry_dino",
    "Predator's Claw": "predators_fang", "Shackles": "schackles",
    "Fossil: Skull": "fossil_right_skull", "Fossil: Spine": "fossil_right_spine", "Fossil: Tail": "fossil_right_tail",
    "Fossil: Tooth": "fossil_right_tooth", "Dino Egg": "dino_egg_0"}


def key(name):
    return re.sub(r"[^a-z0-9]", "", name.lower().replace("’", "'"))


def shown():
    """Names that the page shows: every character, every item that the search can find, and what the builds and the character effects name."""
    data = json.loads((ROOT / "data" / "game.json").read_text(encoding="utf-8"))
    builds = [json.loads((ROOT / "data" / file).read_text(encoding="utf-8")) for file in ("builds.json", "builds_endless.json")]
    texts = json.dumps(builds, ensure_ascii=False) + json.dumps([c["effects"] for c in data["characters"]], ensure_ascii=False)
    for part in FOLDERS:
        for entry in data[part]:
            if part == "characters" or part == "items" and float(entry["price"] or 0) > 1 or re.search(r"(?<![\w-])" + re.escape(entry["name"]), texts):
                yield part, entry["name"]


def sources(paths):
    """The file of each icon, or None: [(part, name, path)]."""
    found = {}
    for path in paths:
        folder, _, file = path.rpartition("/")
        found[folder, key(re.sub(r"(_icon)?\.png$", "", file)), "_icon." in file] = path
    for part, name in shown():
        names = [key(FILES[name])] if name in FILES else [key(name)]
        yield part, name, next((found[folder, n, icon] for icon in (True, False) for n in names
                                for folder in FOLDERS[part] if (folder, n, icon) in found), None)


def main():
    kit = Path(sys.argv[1])
    icons = [(part, name, path) for part, name, path in sources(
        [p.relative_to(kit).as_posix() for p in kit.rglob("*.png")])]
    for part, name, path in icons:
        if not path:
            print(f"No icon for {name} ({part})")
    icons = [icon for icon in icons if icon[2]]
    from PIL import Image
    sheet = Image.new("RGBA", (COLUMNS * CELL, -(-len(icons) // COLUMNS) * CELL))
    places = {part: {} for part in FOLDERS}
    for index, (part, name, path) in enumerate(icons):
        image = Image.open(kit / path).convert("RGBA")
        image = image.crop(image.getbbox())
        image.thumbnail((CELL - 4, CELL - 4), Image.LANCZOS)
        column, row = index % COLUMNS, index // COLUMNS
        sheet.paste(image, (column * CELL + (CELL - image.width) // 2, row * CELL + (CELL - image.height) // 2))
        places[part][name] = index
    (ROOT / "assets" / "icons").mkdir(parents=True, exist_ok=True)
    sheet.save(ROOT / "assets" / "icons" / "icons.webp", quality=85, method=6)
    (ROOT / "assets" / "icons" / "icons.json").write_text(json.dumps(
        {"columns": COLUMNS, "rows": sheet.height // CELL, **places}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(icons)} icons")


if __name__ == "__main__":
    main()
