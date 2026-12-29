"""Give the statistics extracted from the game priority over the wiki in data/game.json.

Usage: python3 scripts/apply_game_data.py path/to/brotato_data.en.json

The input file comes from the public GitHub repository mojimoon/brotato, folder public/data.
Its author decompiled the game with GDRE Tools. Run extract_data.py first.
The wiki still gives what the file leaves out: unlock conditions, attack kinds and the
display texts of weapons, whose numbers this script compares with the game.
"""
import html
import json
import re
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data" / "game.json"
STATS = {
    "stat_max_hp": "Max HP", "stat_hp_regeneration": "HP Regeneration", "stat_lifesteal": "Life Steal",
    "stat_percent_damage": "Damage", "stat_melee_damage": "Melee Damage", "stat_ranged_damage": "Ranged Damage",
    "stat_elemental_damage": "Elemental Damage", "stat_attack_speed": "Attack Speed",
    "stat_crit_chance": "Crit Chance", "stat_engineering": "Engineering", "stat_range": "Range",
    "stat_armor": "Armor", "stat_dodge": "Dodge", "stat_speed": "Speed", "stat_luck": "Luck",
    "stat_harvesting": "Harvesting", "stat_curse": "Curse", "stat_levels": "Level",
}
# The game names upgrades and item groups a little differently.
SHORT = {k.removeprefix("stat_"): v for k, v in STATS.items()}
# Texts that the input file renders without one of their values. The wiki text stays.
INCOMPLETE = {"Axolotl", "Sunken Bell"}


def key(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())


def text(effect):
    """Plain text of an effect, with its values."""
    source = effect.get("text", {})
    out = source.get("en", "")
    for index, arg in enumerate(source.get("args", [])):
        out = out.replace("{%d}" % index, f"{arg['value']:g}")
    out = re.sub(r'<scaling[^>]*type="(\w+)" value="(-?[\d.]+)"[^>]*>',
                 lambda m: f"{float(m[2]) * 100:g}% {STATS.get('stat_' + m[1], m[1].title())} ", out)
    out = html.unescape(re.sub(r"<[^>]+>", "", out)).replace("’", "'").replace("Ⅱ", "II")
    out = re.sub(r"(\d) %", r"\1%", out)
    out = out.replace("+-", "-")
    out = re.sub(r"^% ", "", out)
    out = re.sub(r"^([+-]\d+) (XP Gain|Crit Damage)", r"\1% \2", out)
    out = re.sub(r"(?<=[a-z]) ?\+(?=\d+% [A-Z])", " + ", out)
    return re.sub(r" ?\+?\)", ")", re.sub(r"\( \+ ", "(", re.sub(r"\s+", " ", out))).strip()


def scaling(stats):
    return {STATS.get(stat, stat): share for stat, share in stats}


def burn(effect):
    burning = effect["burning_data"]
    return {"damage": burning["damage"], "seconds": burning["duration"], "chance": burning["chance"],
            "scaling": scaling(burning["scaling_stats"])}


def tone(effect):
    """Color that the game gives to an effect: red for a weakness, green for a strength, none for a rule."""
    source = effect["text"]["en"]
    return "weakness" if "zvr" in source else "strength" if "zvg" in source else "rule"


def spawn(effects):
    """The turret, trap or mine that a weapon or an item places: damage and shots per second."""
    for effect in effects:
        raw = effect.get("structure_stats")
        if not raw or effect["script"] not in ("turret_effect", "structure_effect") or raw["is_healing"]:
            continue
        extra = effect.get("extra", {})
        wait = extra.get("spawn_cooldown", -1)
        out = {"damage": raw["damage"], "scaling": scaling(raw["scaling_stats"]),
               "perSecond": raw["nb_projectiles"] * 60 / raw["cooldown"] if wait < 0 else extra.get("nb_darts", 1) / wait,
               "pierce": [raw["piercing"], raw["piercing_dmg_reduction"]]}
        if " in an area" in effect["text"]["en"]:
            out["area"] = True
        if "nb_darts" in extra or raw["nb_projectiles"] > 1:
            out["scattered"] = True
        for part in effect.get("structure_effects", []):
            if part.get("burning_data"):
                out["burn"] = burn(part)
        if out["damage"] > 1 or "burn" in out:
            return out
    return None


def pet(effects):
    """The direct attacks of a pet: damage and attacks per second."""
    for effect in effects:
        if effect["script"].endswith("_effect") and " pet " in effect["text"]["en"] and "weapon_stats" in effect:
            raw = effect["weapon_stats"]
            out = {"damage": raw["damage"], "scaling": scaling(raw["scaling_stats"]), "perSecond": 60 / raw["cooldown"]}
            if effect.get("burning_data"):
                out["burn"] = burn(effect)
            return out
    return None


def helpers(effects):
    """Sources of damage that are neither a turret nor a simple pet: Alien Eyes and Bot-O-Mine."""
    for effect in effects:
        raw = effect.get("weapon_stats")
        if effect["script"] == "bot_o_mine_effect":  # both parts follow the stats of the pets and the speed of the structures
            both = {"damage": raw["damage"], "scaling": scaling(raw["scaling_stats"]), "critFactor": raw["crit_damage"], "pet": True}
            return [{**both, "perSecond": 60 / raw["cooldown"]}, {**both, "perSecond": 1 / effect["text"]["args"][1]["value"], "area": True}]
        if effect["key"] == "alien_eyes":
            return [{"damage": raw["damage"], "scaling": scaling(raw["scaling_stats"]), "critFactor": raw["crit_damage"],
                     "perSecond": effect["value"] / effect["effect_cooldown"], "scattered": True}]
    return None


def weapon_stats(entry):
    """Numbers of one weapon tier that the ranking uses."""
    raw = entry["stats"]
    out = {"damage": raw["damage"], "scaling": scaling(raw["scaling_stats"]), "projectiles": raw.get("nb_projectiles", 1),
           "cooldownFrames": raw["cooldown"], "recoil": raw["recoil_duration"], "crit": raw["crit_chance"],
           "critFactor": raw["crit_damage"], "range": raw["max_range"], "lifeSteal": raw["lifesteal"]}
    if raw.get("attack_type") is not None:
        out["attack"] = "both" if raw["alternate_attack_type"] else ("thrust", "sweep")[raw["attack_type"]]
    if raw.get("nb_projectiles") and raw.get("piercing_dmg_reduction", 0.5) != 0.5:
        out["pierceLoss"] = raw["piercing_dmg_reduction"]  # 0.5 for the other weapons
    if raw.get("nb_projectiles") and raw.get("bounce_dmg_reduction", 0.5) != 0.5:
        out["bounceLoss"] = raw["bounce_dmg_reduction"]  # 0.5 for the other weapons
    if raw.get("piercing"):
        out["pierce"] = [raw["piercing"], raw["piercing_dmg_reduction"]]
    if raw.get("bounce"):
        out["bounce"] = [raw["bounce"], raw["bounce_dmg_reduction"]]
    if raw["additional_cooldown_every_x_shots"] > 0:
        out["longCooldown"] = [raw["additional_cooldown_every_x_shots"], raw["additional_cooldown_multiplier"]]
    for effect in entry["effects"]:
        if effect["key"].startswith("effect_explode"):
            out["explode"] = effect.get("extra", {}).get("chance", 1)
        elif effect.get("burning_data"):
            out["burn"] = burn(effect)
        elif effect["script"] == "projectiles_on_hit_effect":
            shot = effect["weapon_stats"]
            out["onHit"] = {"count": effect["value"], "damage": shot["damage"], "aimed": effect["auto_target_enemy"],
                            "scaling": scaling(shot["scaling_stats"]), "bounce": shot["bounce"]}
        elif effect["key"] in ("pierce_on_crit", "bounce_on_crit"):
            out["critPierce" if effect["key"] == "pierce_on_crit" else "critBounce"] = effect["value"]
        elif effect["key"] == "EFFECT_WEAPON_STACK":
            out["damagePerOtherCopy"] = effect["value"]
        elif effect["key"] == "modify_every_x_projectile":
            out["critEvery"] = effect["value"]
        elif effect["key"] in STATS and effect["script"] == "effect" and not effect["text_key"]:
            out.setdefault("gives", {})[STATS[effect["key"]]] = effect["value"]
    if placed := spawn(entry["effects"]):
        out["spawn"] = placed
    return out


def banned(entry, items):
    """What the shop never offers to a character: upgrades, groups of items by stat, items."""
    groups = {SHORT[p] for g in entry["banned_item_groups"] for p in re.split("_and_", g.replace("consumable_heal", "")) if p in SHORT}
    if "melee_and_ranged_damage" in entry["banned_item_groups"]:
        groups |= {"Melee Damage", "Ranged Damage"}
    return {"upgrades": sorted(SHORT[u.removeprefix("upgrade_")] for u in entry["banned_upgrades"]),
            "groups": sorted(groups), "items": sorted({items[i] for i in entry["banned_items"] if i in items})}


def apply(data, game):
    """Update data in place and return the list of changes."""
    changes = []

    def put(entry, field, value):
        if value and entry[field] != value:
            changes.append(f"{entry['name']}, {field}: {entry[field]} -> {value}")
            entry[field] = value

    weapons = {}
    for entry in game["weapons"]:
        weapons.setdefault(key(entry["name"]), {})[str(entry["tier"] + 1)] = entry
    names = {}
    for weapon in data["weapons"]:
        tiers = weapons[key(weapon["name"])]
        if set(tiers) != set(weapon["tiers"]):
            raise SystemExit(f"{weapon['name']}: the tiers differ")
        for tier, entry in tiers.items():
            shown, names[entry["id"]] = weapon["tiers"][tier], weapon["name"]
            shown["stats"] = weapon_stats(entry)
            found = re.match(r"[\d.]+", shown["damage"])
            if float(found[0]) != entry["stats"]["damage"]:
                raise SystemExit(f"{weapon['name']} {tier}: the damage differs")
            if str(entry["value"]) != str(shown["price"]):
                raise SystemExit(f"{weapon['name']} {tier}: the price differs")
    # Variants share a name: the first one is the item that the shop sells.
    items = {key(i["name"]): i for i in reversed(game["items"])}
    for item in data["items"]:
        entry = items.get(key(item["name"]))
        if not entry:
            continue
        put(item, "price", str(entry["value"]))
        if item["name"] not in INCOMPLETE:
            put(item, "effects", [t for t in map(text, entry["effects"]) if t])
        if placed := spawn(entry["effects"]):
            item["spawn"] = placed
        if companion := pet(entry["effects"]):
            item["pet"] = companion
        if sources := helpers(entry["effects"]):
            item["helpers"] = sources
    names_by_id = {i["id"]: item["name"] for item in data["items"] for i in game["items"] if key(i["name"]) == key(item["name"])}
    characters = {key(c["name"]): c for c in game["characters"]}
    for character in data["characters"]:
        entry = characters[key(character["name"])]
        put(character, "effects", [t for t in map(text, entry["effects"]) if t])
        character["tones"] = [tone(e) for e in entry["effects"] if text(e)]
        put(character, "startingWeapons", [names[w] for w in entry["starting_weapons"]])
        character["banned"] = banned(entry, names_by_id)
        if trees := sum(e["value"] for e in entry["effects"] if e["key"] == "trees"):
            character["trees"] = trees
    for entry in data["characters"] + data["items"]:
        entry["tags"] = [tag.replace(" (Item Tag)", "") for tag in entry["tags"]]
    data["statistics"] = {"gameVersion": game["meta"]["game_version"], "source": "https://github.com/mojimoon/brotato"}
    return changes


if __name__ == "__main__":
    content = json.loads(DATA.read_text(encoding="utf-8"))
    for change in apply(content, json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))):
        print(change)
    DATA.write_text(json.dumps(content, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
