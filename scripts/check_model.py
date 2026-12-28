"""Check three rules of the calculation in generate_builds.py: negative armor, enemies hit, dodge cap.

Usage: python3 scripts/check_model.py
"""
import json
import sys

import generate_builds as model

# Share of the damage taken with each amount of armor.
# Source: https://brotato.wiki.spellsandguns.com/Armor
DAMAGE_TAKEN = {-100: 1.87, -30: 1.67, -15: 1.5, 0: 1, 15: 0.5, 30: 0.33}


def check_armor():
    """The survival stays positive and follows the values of the wiki, below zero too."""
    life = lambda armor: model.health([], {"Max HP": 100, "Armor": armor}, [], {})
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
    return explode * 3 + (1 - explode) * direct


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


def check_dodge():
    """No upgrade is spent on dodge once the cap is reached, and no build aims above the cap."""
    problems, builds = [], json.loads((model.DATA_FOLDER / "builds.json").read_text(encoding="utf-8"))
    for entry in builds["characters"]:
        name = entry["character"]
        profile = model.CHARACTERS[name]
        limit = model.cap(profile, "Dodge")
        for build in entry["builds"] + entry.get("withoutExpansions", []):
            copies = [(model.WEAPONS[w["name"]], w["count"]) for w in build["weapons"]]
            for point, run in zip(model.CHECKPOINTS, model.evaluate(copies, name)["runs"]):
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
    armor, (targets, alone), dodge = check_armor(), check_targets(), check_dodge()
    print(f"Weapons that hit one enemy at a time: {', '.join(alone)}")
    for title, found in (("Negative armor", armor), ("Enemies hit", targets), ("Dodge cap", dodge)):
        print(f"{title}: {'; '.join(found) or 'correct'}")
    sys.exit(bool(armor or targets or dodge))
