"""Check the rules of the calculation in generate_builds.py: negative armor, enemies hit, dodge cap, Endless factor,
enemies, Giant Belt, Tardigrade, items for structures.

Usage: python3 scripts/check_model.py
"""
import json
import math
import re
import sys

import enemies
import generate_builds as model
import item_rules

# Share of the damage taken with each amount of armor.
# Source: https://brotato.wiki.spellsandguns.com/Armor
DAMAGE_TAKEN = {-100: 1.87, -30: 1.67, -15: 1.5, 0: 1, 15: 0.5, 30: 0.33}

# How much stronger the enemies are after wave 20.
# Source: https://brotato.wiki.spellsandguns.com/Endless_Mode
ENDLESS_FACTOR = {20: 0, 21: 0.02, 25: 0.3, 30: 1.1, 35: 2.4, 36: 2.99, 40: 6.3}


# Effect that Giant Belt keeps, in percent.
# Source: https://brotato.wiki.spellsandguns.com/Giant_Belt
BELT_EFFECT = {38: 100, 39: 94, 40: 79, 45: 38, 50: 22, 60: 9, 75: 3, 100: 1}

# Health and damage on Danger 5, worked out by hand from https://brotato.wiki.spellsandguns.com/Enemies
ENEMY_VALUES = {("Baby Alien", 20): (57.4, 17.36), ("Helmet Alien", 30): (603.26, 88.2), ("Bruiser", 40): (9539.0, 359.23)}


def check_armor():
    """The survival stays positive and follows the values of the wiki, below zero too."""
    life = lambda armor: model.survival([], {"Max HP": 100, "Armor": armor}, [], {})[0]
    problems = [f"Armor {armor}: {life(0) / life(armor):.3f} of the damage taken instead of {expected}"
                for armor, expected in DAMAGE_TAKEN.items() if abs(life(0) / life(armor) - expected) > 0.006]
    lives = [life(armor) for armor in range(-200, 201)]
    if min(lives) <= 0 or lives != sorted(lives):
        problems.append("Armor: the survival is not positive, or does not grow with the armor")
    return problems


def expected_targets(stats):
    """Enemies hit in a crowd of three, from the statistics of the weapon alone."""
    if "attack" in stats:
        direct = {"thrust": 2, "sweep": 3, "both": 2.5}[stats["attack"]]
    else:
        count, loss = stats.get("pierce") or stats.get("bounce") or (0, 0)
        direct = 1 + (1 - loss if count >= 1 else 0) + ((1 - loss) ** 2 if count >= 2 else 0)
        if more := stats.get("critPierce", stats.get("critBounce")):  # no loss for these weapons: a critical hit reaches the whole crowd from two more targets
            critical = stats["crit"] * stats["critFactor"]
            share = critical / (critical + 1 - stats["crit"])
            direct = 1 + share * min(2, more)
    explode = stats.get("explode", 0)
    reach = 1 + 0.15 * stats["range"] / 100 if "attack" in stats else 1  # a longer melee weapon reaches more enemies
    direct *= reach
    return explode * max(3, direct) + (1 - explode) * direct


def check_targets():
    """A weapon without pierce, bounce or explosion hits one enemy, and the others hit what they can."""
    problems, alone = [], []
    for name, weapon in model.WEAPONS.items():
        for tier, content in weapon["tiers"].items():
            stats = content["stats"]
            read = {k: v for k, v in model.read_weapon(weapon, int(tier)).items() if k != "onHit"}
            result = model.weapon_damage(read, 1, {}, {}, 1)
            found, expected = result.crowd / result.one, expected_targets(stats)
            if abs(found - expected) > 0.001:
                problems.append(f"{name}, tier {tier}: {found:.2f} enemies hit instead of {expected:.2f}")
            if expected == 1 and name not in alone:
                alone.append(name)
    if "Boomerang" not in alone:
        problems.append("Boomerang: more than one enemy hit without pierce")
    pistol = model.read_weapon(model.WEAPONS["Pistol"], 1)  # pierces once, and loses half of its damage each time
    if (found := model.enemies_hit(pistol, {"Bounce": 1}, {})) != 1.75:
        problems.append(f"Pistol with Ricochet: {found} enemies hit instead of 1.75")
    return problems, alone


def check_endless():
    """The Endless factor follows the table of the wiki."""
    return [f"Wave {wave}: {model.endless_factor(wave):.3f} instead of {expected}"
            for wave, expected in ENDLESS_FACTOR.items() if abs(model.endless_factor(wave) - expected) > 0.006]


def check_enemies():
    """The effect of Giant Belt follows the table of the wiki, and the growth of an enemy its example."""
    problems = [f"Giant Belt, wave {wave}: {model.belt_effect(wave):.1%} instead of {expected}%"
                for wave, expected in BELT_EFFECT.items() if abs(100 * model.belt_effect(wave) - expected) > 0.6]
    for (name, wave), expected in ENEMY_VALUES.items():
        found = model.enemy(name, wave)
        if any(abs(a - b) > 0.01 for a, b in zip(found, expected)):
            problems.append(f"{name}, wave {wave}: {found} instead of {expected}")
    return problems


def check_lost_damage():
    """Lost damage worked out by hand, and the numbers of enemies that an independent list gives.

    Source of the numbers: the Wave Info mod, read at https://note.com/mmgrr/n/nbf105fb386f9
    """
    cases = {(1, 0, 1): 1, (2, 0, 1): 1 / 2, (0.6, 0, 1): 1 / 1.2, (0.5, 0.5, 2): 1 / 1.125}
    problems = []
    for (hit, chance, factor), expected in cases.items():
        found = enemies.share_used(50 * math.log(hit), chance, factor)
        if abs(found - expected) > 0.001:
            problems.append(f"Hit of {hit} times the health: {found:.3f} of the damage used instead of {expected:.3f}")
    for (wave, name), expected in {(12, "Chaser"): 110, (12, "Pursuer"): 11, (16, "Buffer"): 30, (20, "Helmet Alien"): 114, (20, "Horned Bruiser"): 24}.items():
        if (found := enemies.numbers(wave)[name]) != expected:
            problems.append(f"Wave {wave}: {found} {name} instead of {expected}")
    if enemies.numbers(30) != enemies.numbers(20) or enemies.numbers(22) != enemies.numbers(12):
        problems.append("Endless does not repeat the waves 11 to 20")
    return problems


def check_special_effects():
    """The mark of Diver, the explosions of Ogre and the free slot of Captain, against a slower calculation of the same rule."""
    problems, waves = [], ((1, 1), (12, 1))
    kinds = enemies.alive(waves)
    if abs(sum(share for _, share in kinds) - 1) > 1e-9:
        problems.append("The shares of the enemies do not add up to 1")
    for dps, strong, pause in ((50, 200, 0.8), (10, 40, 2), (10, 40, 6)):
        time, step = 0, 0.002
        for health, share in kinds:
            left, clock = health, 0
            while left > 0:  # marked for 3 seconds from each hit of the Harpoon Gun
                since = clock - pause / 2
                left -= step * (strong if since >= 0 and since % pause < 3 else dps)
                clock += step
            time += share * clock / health
        found = enemies.marked_gain(dps, strong, pause, 3, waves)
        if pause <= 3 and abs(found * time * dps - 1) > 0.02:
            problems.append(f"Mark every {pause} s: {found:.2f} times the damage instead of {1 / (time * dps):.2f}")
        if not 1 <= found <= strong / dps:
            problems.append(f"Mark every {pause} s: {found:.2f} times the damage is out of bounds")
    weakest, strongest = min(kinds)[0], max(kinds)[0]
    for hit, expected in ((weakest, 0), (strongest * 2.1, 1)):
        found = enemies.share_doubled(round(50 * math.log(hit)), 0, 1, waves)
        if abs(found - expected) > 1e-9:
            problems.append(f"Hits of {hit:.0f}: {found:.2f} of them deal twice the health instead of {expected}")
    model.use("endless")
    captain = model.CHARACTERS["Captain"]
    if [model.free_slots(captain, wave) for wave in (1, 20, 21, 40)] != [1, 1, 0, 0]:
        problems.append("Captain does not keep one slot free until wave 20")
    return problems


def check_tardigrade():
    """Tardigrade is never bought by a build that loses health every second, and only the common note names it in Endless."""
    harmful = [e["name"] for e in model.DATA["items"] + model.DATA["weapons"] + model.DATA["characters"]
               if re.search(r"You take \d+ damage per second", " ".join([*e.get("effects", []), e.get("special") or ""]))]
    problems = [] if len(harmful) == 5 else [f"Sources of self-damage changed: {', '.join(harmful)}"]
    entries = [(mode, entry) for mode in model.MODES.values()
               for entry in json.loads((model.DATA_FOLDER / mode.file).read_text(encoding="utf-8"))["characters"]]
    for mode, entry in entries:
        for build in entry["builds"] + entry.get("withoutExpansions", []):
            hurt = entry["character"] in harmful or any(f'"{name}"' in json.dumps({**build, "avoidItems": []}) for name in harmful)
            if "Tardigrade" in json.dumps(build["items"]) and (hurt or mode.endless) or (build.get("tardigrade") == "buy" and hurt):
                problems.append(f"{entry['character']} / {build['name']}")
            shop = {i["name"]: i["reason"] for i in build["shop"]}
            if "Tardigrade" in shop and any(name in shop and "Not with Tardigrade" not in shop[name] for name in harmful):
                problems.append(f"{entry['character']} / {build['name']}: Tardigrade and self-damage in the shop targets, without a word")
    return problems


def check_structures():
    """Values of the wiki for the items that strengthen structures, and the texts read by the rules of the items."""
    turret, stats = model.ITEMS["Turret"]["spawn"], {"Engineering": 50, "Attack Speed": 100, "Crit Chance": 50}
    rate = lambda name: model.spawn_damage(turret, model.add(stats, model.item_stats(model.ITEMS[name], {}).stats
                                                             if name else {}), True, {})[0]
    # Improved Tools gives +10% Attack Speed, and half of the 110% to the structures. Pile of Books: 55% critical hits, ×2, +3 Engineering.
    hit = lambda engineering: turret["damage"] + turret["scaling"]["Engineering"] * engineering
    expected = {"Improved Tools": 1.55, "Clockwork Wasp": 1.1, "Pile of Books": 1.55 * hit(53) / hit(50)}
    problems = [f"{name}: ×{rate(name) / rate(None):.3f} instead of ×{factor:.3f}"
                for name, factor in expected.items() if abs(rate(name) / rate(None) - factor) > 0.001]
    effects = [e for item in model.DATA["items"] for e in item["effects"]]
    own = [e for entry in model.DATA["characters"] for e in entry["effects"]]
    problems += [f"{rule}: no character has this effect" for rule, *_ in item_rules.NEEDS + item_rules.USELESS if not item_rules.said(rule, own)]
    return problems + [f"{text}: no item has this effect" for *_, text in item_rules.NEEDS + item_rules.USELESS if not item_rules.said(text, effects)]


def check_dodge(mode):
    """No upgrade is spent on dodge once the cap is reached, and no build aims above the cap."""
    model.use(mode.name)
    problems, builds = [], json.loads((model.DATA_FOLDER / mode.file).read_text(encoding="utf-8"))
    for entry in builds["characters"]:
        name = entry["character"]
        profile = model.CHARACTERS[name]
        limit = model.cap(profile, "Dodge")
        for build in entry["builds"] + entry.get("withoutExpansions", []):
            copies = [(model.WEAPONS[w["name"]], w["count"]) for w in build["weapons"]]
            for point, run in zip(mode.points, model.evaluate(copies, name)["runs"]):
                if not run["added"].get("Dodge"):
                    continue
                before = model.final(model.add(run["raw"], {"Dodge": -model.UPGRADES["Dodge"]}), profile)
                if before.get("Dodge", 0) >= limit:
                    problems.append(f"{name} / {build['name']}, wave {point['wave']}: dodge bought above {limit}%")
            aim = build["targets"].get("Dodge")
            if aim is not None and model.number(str(aim)) > limit:
                problems.append(f"{name} / {build['name']}: {aim} dodge to reach, above {limit}%")
    return problems


if __name__ == "__main__":
    armor, (targets, alone), endless = check_armor(), check_targets(), check_endless()
    foes, tardigrade, structures = check_enemies() + check_lost_damage() + check_special_effects(), check_tardigrade(), check_structures()
    dodge = [problem for mode in model.MODES.values() for problem in check_dodge(mode)]
    print(f"Weapons that hit one enemy at a time: {', '.join(alone)}")
    for title, found in (("Negative armor", armor), ("Enemies hit", targets), ("Dodge cap", dodge), ("Endless factor", endless), ("Enemies, lost damage and Giant Belt", foes), ("Tardigrade and self-damage", tardigrade), ("Structures and item rules", structures)):
        print(f"{title}: {'; '.join(found) or 'correct'}")
    sys.exit(bool(armor or targets or dodge or endless or foes or tardigrade or structures))
