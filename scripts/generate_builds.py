"""Work out two or three builds per character and per mode from data/game.json.

Danger 5 goes to data/builds.json, Endless to data/builds_endless.json.

Usage: python3 scripts/generate_builds.py [character ...]

With names, only these characters are computed again. The others stay as they are.
No build is copied from a guide. The reasoning follows the one that guides explain:
1. Read what the character boosts or removes (characters.py).
2. Compare weapons by the damage they really deal with those stats.
3. Add the upgrade that gains the most, one at a time, so damage and survival stay balanced.
4. Judge an item by everything it adds and removes, compared with its price.
The constants below are the assumptions of the method. scripts/rules.md explains them.
"""
import json
import math
import re
import sys
from datetime import date
from multiprocessing import Pool
from pathlib import Path
from statistics import median
from types import SimpleNamespace

import calibration as tune
import economy
import enemies
import item_rules
from item_effects import AT_LEAST, EXACT, UNKNOWN
from characters import ALL_DAMAGE, CHARACTERS

DATA_FOLDER = Path(__file__).resolve().parent.parent / "data"

# Points of the run where the build is measured: the wave, the weapon tier and the number of
# upgrades that the items bought since the start are worth. Each level adds one more upgrade.
CHECKPOINTS = [{"wave": 5, "tier": 1, "items": 1}, {"wave": 14, "tier": 3, "items": 10},
               {"wave": 20, "tier": 4, "items": 20}]
ENDLESS_WAVES = (30, 40)   # with wave 20, the waves where the two bosses appear together
LAST_NORMAL = 20
SHOP_KEYS = 8          # places kept for the items that add the most to the fight
TOUGHNESS_HALVED = 20 # waves after wave 20 until damage counts twice as much as health, Armor and healing
MIX_GAIN = 0.02       # score that a second weapon must add to be recommended
MIX_STARTS = 10       # starting weapons for which mixes are tried, best ones first
STRONG, AVERAGE = 90, 75   # strength at one wave, in percent of the best build, for these two words on the page
WEAK_THIRD = 75       # strength, in percent of the best build, under which the third may share a weapon.
                      # If it stays under this strength, it is left out
WAVES_AROUND = 2      # waves before and after a measured wave whose enemies count in the lost damage
CROWD = 3             # enemies close enough to be hit together
THRUST_TARGETS = 2    # enemies hit by a thrust in a crowd
SCATTER = 1 / 3       # share of the projectiles that hit when they leave in all directions
SPECIAL_ITEMS = ("Ricochet", "Bandana", "Sharp Bullet")   # change the enemies hit by the projectiles
SPECIAL_COST = 3      # tier II upgrades given up for one of these items
STRUCTURE_CRIT = 2    # critical factor of the structures, once Pile of Books lets them crit
PET_SHARE = 0.5       # part of each damage stat that a pet of Beast Master gains: supposed, the game does not show it
GARDEN_SECONDS = 15   # between two fruits of the Garden
MIN_REACH = {"melee": 125, "ranged": 250}
# Enemies used to judge Giant Belt and Tardigrade: health, health per wave, damage, damage per wave, before Danger 5.
# Source: page "Enemies" of the Brotato Wiki. The growth starts after the first wave.
ENEMIES = {"Baby Alien": (3, 2, 1, 0.6), "Helmet Alien": (8, 4, 1, 1), "Bruiser": (20, 11, 2, 0.85)}
DANGER_5 = 1.4        # health and damage of the enemies
OTHER_STAT_WEIGHT = 0.25   # value of a stat outside the model, compared with a modelled upgrade
OTHER_STATS = {"Luck", "Harvesting"}

BASE = {"Max HP": 10}
CAPS = {"Dodge": 60, "Crit Chance": 100}
ALIASES = {"Dodge Chance": "Dodge", "Lifesteal": "Life Steal"}
DEFENSE = ("Armor", "Max HP", "Dodge", "HP Regeneration", "Life Steal")
PERCENT = {"Life Steal", "Damage", "Attack Speed", "Crit Chance", "Dodge", "Speed"}

DATA = json.loads((DATA_FOLDER / "game.json").read_text(encoding="utf-8"))
CLASSES = {c["name"]: c["bonuses"] for c in DATA["classes"]}
UPGRADES = {u["stat"]: u["tiers"][1] for u in DATA["upgrades"]}
WEAPONS = {w["name"]: w for w in DATA["weapons"]}
ITEMS = {i["name"]: i for i in DATA["items"]}
ENTRIES = {c["name"]: c for c in DATA["characters"]}
for _name, _profile in CHARACTERS.items():
    _profile["trees"] = ENTRIES[_name].get("trees", 0)


def number(text):
    return float(re.search(r"-?[\d.]+", text)[0])


# ---------------------------------------------------------------- modes
# The formulas come from the pages "Endless Mode", "Materials" and "Experience" of the Brotato Wiki.

def endless_factor(wave):
    """How much stronger the enemies are after wave 20. Their damage is multiplied by 1 + this factor."""
    after = max(0, wave - LAST_NORMAL)
    return after * (after + 1) / 200 * (2 + 0.2 * max(0, wave - 35))


def enemy(name, wave):
    """Health of an enemy, and damage of one of its hits before armor."""
    health, more_health, hit, more_damage = ENEMIES[name]
    factor = endless_factor(wave)
    return ((health + more_health * (wave - 1)) * DANGER_5 * (1 + 2.25 * factor),
            (hit + more_damage * (wave - 1)) * DANGER_5 * (1 + factor))


def belt_effect(wave):
    """Share of its effect that Giant Belt keeps. This formula gives the table of its wiki page."""
    return min(1, 5 / max(1, endless_factor(wave)))


def toughness_weight(wave):
    """Weight of health, Armor and healing in the score: 1 until wave 20, 2/3 at wave 30 and 1/2 at wave 40.

    Damage and Dodge keep a weight of 1. After wave 20, one hit ends up taking all the health, but Dodge still avoids it.
    """
    return 1 / (1 + max(0, wave - LAST_NORMAL) / TOUGHNESS_HALVED)


def damage_weight(wave):
    """Weight of damage in the score of Danger 5: high at the start, lower than survival at the end."""
    return next((share for last, share in tune.DAMAGE_WEIGHTS.items() if wave <= last), tune.DAMAGE_WEIGHTS[LAST_NORMAL])


def big_hit(wave):
    """Damage of one strong hit, between the known waves. After wave 20 it follows the damage of the enemies."""
    if wave <= 14:
        return tune.BURST_DAMAGE_V5 + (tune.BURST_DAMAGE_V14 - tune.BURST_DAMAGE_V5) * max(0, wave - 5) / 9
    if wave <= LAST_NORMAL:
        return tune.BURST_DAMAGE_V14 + (tune.BURST_DAMAGE_V20 - tune.BURST_DAMAGE_V14) * (wave - 14) / 6
    return tune.BURST_DAMAGE_V20 * (1 + endless_factor(wave))


def material_chance(wave):
    """Chance that an enemy drops a material."""
    return max(0.5, 1 - 0.015 * wave)


def price(wave, base):
    return (base + wave + base * wave / 10) * (1 + endless_factor(wave) / 5)


def endless_items(wave):
    """Upgrades that the items are worth after wave 20: fewer materials, higher prices."""
    middle, last = CHECKPOINTS[-2:]
    pace = (last["items"] - middle["items"]) / (last["wave"] - middle["wave"])
    typical = median(number(i["price"]) for i in DATA["items"] if number(i["price"]))
    return last["items"] + sum(pace * material_chance(w) / material_chance(LAST_NORMAL) * price(LAST_NORMAL, typical) / price(w, typical)
                               for w in range(LAST_NORMAL + 1, wave + 1))


# "measured" is the number of points that count in the score, from the last one: the page shows them.
MODES = {"danger-5": SimpleNamespace(name="danger-5", file="builds.json", points=CHECKPOINTS, measured=3, endless=False),
         "endless": SimpleNamespace(name="endless", file="builds_endless.json", measured=3, endless=True, points=[
             *CHECKPOINTS, *({"wave": w, "tier": 4, "items": endless_items(w)} for w in ENDLESS_WAVES)])}
mode = MODES["danger-5"]


def use(name):
    """Choose the mode of the next calculations."""
    global mode
    mode = MODES[name]


def slot_count(profile):
    """Most weapons held at the points of the mode."""
    slots = profile.get("weapons", 6)
    return max(slots[:len(mode.points)]) if isinstance(slots, tuple) else slots


# ---------------------------------------------------------------- weapons

def read_weapon(weapon, tier):
    """Statistics of a weapon at this tier, or at the closest one."""
    raw_tiers = {int(t): v["stats"] for t, v in weapon["tiers"].items()}
    found = min(raw_tiers, key=lambda t: (abs(t - tier), t))
    raw = raw_tiers[found]
    kind = "melee" if "attack" in raw else "ranged"
    if kind == "melee":
        targets = {"thrust": THRUST_TARGETS, "sweep": CROWD, "both": (THRUST_TARGETS + CROWD) / 2}[raw["attack"]]
    else:
        targets = None  # see enemies_hit
    return {**raw, "name": weapon["name"], "classes": weapon["classes"], "kind": kind, "targets": targets, "tier": found}


def pierced(pierce):
    count, loss = pierce
    return sum((1 - loss) ** i for i in range(min(CROWD, count + 1)))


def enemies_hit(weapon, stats, profile, critical=False):
    """Enemies of a crowd hit by one attack. A projectile bounces first, then pierces, and loses damage each time."""
    if weapon["kind"] == "melee":
        return weapon["targets"] * (1 + tune.MELEE_RANGE_TARGETS * reach(weapon, stats) / 100)
    get = lambda stat: int(stats.get(stat, 0))
    bounces = weapon.get("bounce", [0])[0] + get("Bounce") + critical * weapon.get("critBounce", 0)
    pierces = (weapon.get("pierce", [0])[0] + get("Pierce") + profile.get("extra", {}).get("pierce", 0)
               + critical * weapon.get("critPierce", 0))
    loss = min(1, max(0, weapon.get("pierceLoss", 0.5) - get("Piercing Damage") / 100))
    share = total = 1
    for lost in ([weapon.get("bounceLoss", 0.5)] * bounces + [loss] * pierces)[:CROWD - 1]:
        share *= 1 - lost
        total += share
    return total


def tween(seconds):
    """Frames that an animation takes."""
    return 4 if abs(seconds - 0.05) < 1e-9 else math.floor(seconds * 60) + 2


def attack_seconds(weapon, stats, held):
    """Average time between two attacks of a weapon.

    Attack Speed shortens the animations less than the cooldown, so very fast weapons gain less.
    Formula: mojimoon, "Detailed Explanation of Brotato's Weapon Cooldown Mechanics".
    """
    speed = stats.get("Attack Speed", 0) / 100
    base = weapon["cooldownFrames"]
    wait = max(2, math.floor(base / (1 + speed) if speed >= 0 else base * (1 - speed)))
    recoil = weapon["recoil"] / (1 + max(0, speed))
    if weapon["kind"] == "ranged":
        frames = 2 * tween(recoil) - 1
    else:
        swing = max(0.01, 0.2 - speed / 10) + 0.15 * reach(weapon, stats) / min(120, max(70, 70 * (1 + speed / 3)))
        back = 0.2 / (1 + 3 * max(0, speed))
        thrust, sweep = tween(swing / 2), 2 * tween(swing / 4)
        frames = tween(recoil) + tween(back) - 1 + {
            "thrust": thrust, "sweep": sweep, "both": (thrust + sweep) / 2}[weapon["attack"]]
    held = min(6, held)
    spread = min(held * wait / 5, 5 * held)
    delay = (math.floor(max(1, wait - spread)) + 1 + math.ceil(wait + spread)) / 2
    if "longCooldown" in weapon:
        shots, factor = weapon["longCooldown"]
        delay *= 1 + (factor - 1) / shots
    return max((frames + delay) / 60, stats.get("Shortest Pause", 0) / 100)


def reach(weapon, stats):
    """Melee weapons get half of the Range stat. The lowest reach is 25."""
    return max(25, weapon["range"] + stats.get("Range", 0) * (0.5 if weapon["kind"] == "melee" else 1))


def own_stats(weapon, stats, profile):
    """Stats as this weapon sees them, with the bonus that the character gives to its class or kind."""
    bonuses = profile.get("class_bonus")
    if not bonuses:
        return stats
    return add(stats, *(bonuses[c] for c in (*weapon["classes"], weapon["kind"]) if c in bonuses))


# ---------------------------------------------------------------- stats

def add(stats, *others):
    out = dict(stats)
    for other in others:
        for stat, value in other.items():
            out[stat] = out.get(stat, 0) + value
    return out


def gain(profile, stat):
    """Factor that the character applies to everything that changes this stat."""
    gains = profile.get("gains", {})
    percent = gains.get(stat, 0) + (gains.get("All Damage", 0) if stat in ALL_DAMAGE else 0)
    return max(0, 1 + percent / 100)


def final(raw, profile):
    """Stats once the character has changed the gains and converted some stats into others."""
    stats = {stat: value * gain(profile, stat) for stat, value in raw.items()} if "gains" in profile else raw
    if rules := profile.get("per"):
        given = [{stat: amount * int(stats.get(source, 0) / every) * gain(profile, stat)}
                 for stat, amount, source, every in rules if stats.get(source, 0) > 0]
        stats = add(stats, *given)
    # Above its cap, Dodge gives nothing more, not even to the Railgun, whose damage grows with it.
    return {**stats, "Dodge": min(cap(profile, "Dodge"), stats["Dodge"])} if "Dodge" in stats else stats


def class_counts(loadout, profile):
    held = sum(copies for _, copies in loadout)
    counts = {}
    for weapon, copies in loadout:
        for name in weapon["classes"]:
            counts[name] = held if profile.get("shared_classes") else counts.get(name, 0) + copies * profile.get("class_count", 1)
    return {name: min(6, count) for name, count in counts.items() if count > 1}


def class_stats(loadout, profile):
    """Stats given by the weapon classes: each class counts its weapons, from two to six."""
    stats = {}
    for name, count in class_counts(loadout, profile).items():
        for value, stat in re.findall(r"([+-]?\d+)%? ([A-Z][A-Za-z ]+?)(?=,| [+-]?\d|$)", CLASSES.get(name, {}).get(str(count), "")):
            stat = ALIASES.get(stat, stat)
            stats[stat] = stats.get(stat, 0) + int(value)
    return stats


def weapon_count_stats(loadout, profile):
    """Stats that depend on how many weapons are held, on their tiers and on their variety."""
    rules = profile.get("weapon_stats", {})
    held = sum(copies for _, copies in loadout)
    counts = {"weapon": held, "different": len(loadout), "duplicate": held - len(loadout)}
    for weapon, copies in loadout:
        counts[f"tier {weapon['tier']}"] = counts.get(f"tier {weapon['tier']}", 0) + copies
    return add({}, *({s: v * counts.get(rule, 0) for s, v in gives.items()} for rule, gives in rules.items()))


def free_slots(profile, wave):
    """Weapon slots that the character leaves empty during a wave."""
    slots = profile["weapons"]
    return max(slots) - slots[sum(point["wave"] < wave for point in mode.points)]


def level(wave, profile):
    """Level reached at a wave. Usually one level per wave until wave 20. Level n+1 needs (n+3)² experience.

    After wave 20, the enemies give the experience of wave 20, less the materials that they no longer drop.
    """
    earned = [(n + 3) ** 2 if n < LAST_NORMAL else
              (LAST_NORMAL + 2) ** 2 * material_chance(n + 1) / material_chance(LAST_NORMAL) for n in range(wave)]
    if mode.endless and (change := profile.get("xp_wave")):
        earned = [e * max(0, 1 + change * n / 100) for n, e in enumerate(earned)]
    if share := profile.get("free_slot_xp"):  # each weapon slot left empty until a measured wave gives experience
        earned = [e * (1 + share / 100 * free_slots(profile, n + 1)) for n, e in enumerate(earned)]
    left = profile.get("xp", 1) * sum(earned)
    reached = 0
    while left >= (reached + 3) ** 2:
        left -= (reached + 3) ** 2
        reached += 1
    return reached + left / (reached + 3) ** 2


def start_stats(profile, loadout, wave):
    """Stats at a wave before any upgrade, gains not applied yet."""
    levels = level(wave, profile)
    return add(BASE, {"Max HP": levels, "Level": levels, "Wave": wave}, profile.get("stats", {}), class_stats(loadout, profile),
               weapon_count_stats(loadout, profile),
               {k: v * levels for k, v in profile.get("level", {}).items()},
               {k: v * (wave - 1) for k, v in profile.get("wave", {}).items()},
               *({k: v * copies for k, v in weapon.get("gives", {}).items()} for weapon, copies in loadout))


def budget(profile, point):
    return round(level(point["wave"], profile) * profile.get("level_gain", 1) + point["items"] / profile.get("price", 1))


# ---------------------------------------------------------------- score

def clamp(value, limits):
    return min(limits[1], max(limits[0], value))


def scaled(source, stats):
    return source["damage"] + sum(share * max(0, stats.get(stat, 0)) for stat, share in source["scaling"].items())


def waves_around(stats, profile):
    """The waves around the measured one, each with the factor on the health of its enemies. Empty without a wave."""
    if not (wave := int(stats.get("Wave", 0))):
        return ()
    last = wave + WAVES_AROUND if mode.endless else LAST_NORMAL
    base, per_wave = profile.get("enemy_health", (0, 0))
    return tuple((w, DANGER_5 * (1 + 2.25 * endless_factor(w)) * (1 + (base + per_wave * (w - 1) + stats.get("Enemy Health", 0)) / 100))
                 for w in range(max(1, wave - WAVES_AROUND), min(last, wave + WAVES_AROUND) + 1))


def damage_kept(hit, chance, factor, stats, profile, share=enemies.share_kept):
    """Share of the damage that is not lost on dying enemies, over the waves around the measured one."""
    waves = waves_around(stats, profile)
    return share(round(50 * math.log(hit)), round(chance * 50) / 50, round(factor * 20) / 20, waves) if waves else 1


def weapon_damage(weapon, copies, stats, profile, held):
    """Damage per second of the copies of one weapon, on one enemy and on a crowd."""
    stats = own_stats(weapon, stats, profile)
    get = lambda stat: stats.get(stat, 0)
    curse = profile.get("curse_scaling", 0) * get("Curse")
    hit = weapon["damage"] + (copies - 1) * weapon.get("damagePerOtherCopy", 0) + curse + get("Hit")
    hit += sum(share * get(stat) for stat, share in weapon["scaling"].items())
    hit += sum(get(f"{stat} Share") / 100 * max(0, get(stat)) for stat in ("Engineering", "Elemental Damage"))
    explode = weapon.get("explode", 0)
    percent = max(0.05, 1 + (get("Damage") + explode * get("Explosion Damage")) / 100)
    chance = min(1, max(0, weapon["crit"] + get("Crit Chance") / 100))
    if every := weapon.get("critEvery"):
        chance = (1 + (every - 1) * chance) / every
    critical_factor = weapon["critFactor"] + get("Crit Damage") / 100
    critical = 1 + chance * (critical_factor - 1)
    times = max(1, get("Times"))
    if "Elemental Damage" not in weapon["scaling"]:
        times *= profile.get("burning_bonus", 1)
    strong_hit = max(1, hit * percent) * times
    kept = damage_kept(strong_hit, chance, critical_factor, stats, profile)
    projectiles = weapon["projectiles"]
    if weapon["kind"] == "ranged":  # a short reach leaves less time to shoot
        projectiles += profile.get("extra", {}).get("projectiles", 0)
        times *= reach(weapon, stats) / (reach(weapon, stats) + tune.RANGE_UPTIME_OFFSET)
    elif profile.get("still"):  # it waits for the enemies to come within reach
        times *= reach(weapon, stats) / (reach(weapon, stats) + tune.RANGE_UPTIME_OFFSET)
    share = chance * critical_factor / critical  # of the damage, from critical hits
    targets = (1 - share) * enemies_hit(weapon, stats, profile) + share * enemies_hit(weapon, stats, profile, True)
    hits = copies * projectiles * (1 / attack_seconds(weapon, stats, held) + profile.get("extra_attacks", 0))
    one = max(1, hit * percent) * critical * hits * times * kept
    crowd = one * (explode * max(CROWD, targets) + (1 - explode) * targets)
    if shot := weapon.get("onHit"):
        small = max(1, scaled(shot, stats) * percent)
        extra = small * hits * shot["count"] * (1 if shot["aimed"] else SCATTER) * damage_kept(small, 0, 1, stats, profile)
        one += extra
        crowd += extra * targets * min(CROWD, 1 + shot["bounce"])
    burn = max(1, scaled(weapon["burn"], stats)) * percent if "burn" in weapon else 0
    if explode and (puddle := profile.get("explosion_burn")):
        burn = max(burn, scaled(puddle, stats) * percent)
    if (burst := profile.get("burst")) and get("Wave"):  # an enemy that takes twice its health explodes on the others of the group
        blast = burst["damage"] + sum(part * get(stat) for stat, part in burst["scaling"].items())
        blast = max(1, blast * max(0.05, 1 + (get("Damage") + get("Explosion Damage")) / 100))
        doubled = damage_kept(strong_hit, chance, critical_factor, stats, profile, enemies.share_doubled)
        crowd += hits * max(explode * CROWD, targets) * doubled * (CROWD - 1) * blast * damage_kept(blast, 0, 1, stats, profile)
    marks = hits * ("Ranged Damage" in weapon["scaling"])
    return SimpleNamespace(one=one, crowd=crowd, burn=burn, hits=hits, chance=chance, marks=marks, marks_group=marks * targets)


def structure_speed(stats):
    """Factor on the rate of the structures. Improved Tools adds a share of Attack Speed."""
    share = stats.get("Improved Tools", 0) / 100 * max(0, stats.get("Attack Speed", 0))
    return max(0.1, 1 + (stats.get("Structure Speed", 0) + share) / 100)


def spawn_damage(source, stats, structure, profile):
    """Damage per second of a turret, a mine, a pet or an effect of the character."""
    get = lambda stat: stats.get(stat, 0)
    bonus = get("Explosion Damage") if source.get("area") else 0
    rate, crit = source["perSecond"], 1
    chance = min(1, max(0, get("Crit Chance") / 100))
    if structure or source.get("pet"):  # Bot-O-Mine is a pet that also follows the speed of the structures
        rate *= structure_speed(stats)
    if structure:
        crit += (STRUCTURE_CRIT - 1) * chance * min(1, get("Structure Crit"))
    else:
        bonus += get("Damage")
        crit += (source.get("critFactor", 1.5) - 1) * chance
    hit = max(1, scaled(source, stats) * max(0.05, 1 + bonus / 100)) * crit
    hit *= damage_kept(hit, 0, 1, stats, profile)
    if source.get("scattered"):
        rate *= SCATTER
    targets = CROWD if source.get("area") else pierced(source.get("pierce") or (0, 0))
    burn = max(1, scaled(source["burn"], stats)) if "burn" in source else 0
    return hit * rate + burn, hit * rate * targets + burn * CROWD


def pet_source(item):
    """A pet of Beast Master, whose damage also grows with the four damage stats."""
    grown = {stat: item["pet"]["scaling"].get(stat, 0) + PET_SHARE for stat in (*ALL_DAMAGE[1:], "Engineering")}
    return {**item["pet"], "scaling": {**item["pet"]["scaling"], **grown}}


def builder_turret(loadout, stats):
    """The turret of Builder copies the best ranged weapon, and gains projectiles with its range."""
    guns = [w for w, _ in loadout if w["kind"] == "ranged"]
    if not guns:
        return {"damage": 10, "scaling": {"Engineering": 0.8}, "perSecond": 60 / 32}
    gun = max(guns, key=lambda w: w["damage"] * w["projectiles"] / w["cooldownFrames"])
    more = sum(stats.get("Structure Speed", 0) >= step for step in (30, 150, 300))
    return {"damage": gun["damage"], "scaling": {"Engineering": 0.8}, "area": "explode" in gun,
            "perSecond": (gun["projectiles"] + more) * 60 / (gun["cooldownFrames"] + 12), "pierce": gun.get("pierce")}


def damage(loadout, stats, profile, placed=()):
    """Damage per second of everything: on one enemy, then on a crowd."""
    if rule := profile.get("half_wave"):
        source, target, amount = rule
        moved = {**stats, source: 0, target: stats.get(target, 0) + amount * max(0, stats.get(source, 0))}
        halves = [damage(loadout, s, {**profile, "half_wave": None}, placed) for s in (stats, moved)]
        return (*((a + b) / 2 for a, b in zip(halves[0][:2], halves[1][:2])), halves[0][2])
    held = sum(copies for _, copies in loadout)
    parts = [weapon_damage(weapon, copies, stats, profile, held) for weapon, copies in loadout]
    burn = max((p.burn for p in parts), default=0)  # burns do not stack: the strongest one counts, one tick per second
    if "Scared Sausage" in profile.get("items", ()) or stats.get("Scared Sausage"):
        burn = max(burn, (1 + max(0, stats.get("Elemental Damage", 0))) * max(0.05, 1 + stats.get("Damage", 0) / 100))
    one, crowd = sum(p.one for p in parts) + burn, sum(p.crowd for p in parts) + burn * CROWD
    sources = [(s, copies) for weapon, copies in loadout if (s := weapon.get("spawn"))]
    sources += [(ITEMS[name]["spawn"], 1) for name in profile.get("items", ()) if "spawn" in ITEMS.get(name, {})]
    sources += [(s, 1) for s in placed if "critFactor" not in s]
    if profile.get("builder_turret"):
        sources.append((builder_turret(loadout, stats), 1))
    for source, copies in sources:
        single, group = spawn_damage(source, stats, True, profile)
        one, crowd = one + single * copies, crowd + group * copies
    pets = [pet_source(ITEMS[name]) for name in stats if "pet" in ITEMS.get(name, {})]
    for source in [*profile.get("spawns", ()), *pets, *(s for s in placed if "critFactor" in s)]:
        single, group = spawn_damage(source, stats, False, profile)
        one, crowd = one + single, crowd + group
    if profile.get("heal_damage"):
        hurt = healing(loadout, stats, parts) * (1 + max(0, stats.get("Max HP", 0))) * max(0.05, 1 + stats.get("Damage", 0) / 100)
        one, crowd = one + hurt, crowd + hurt
    if (mark := profile.get("mark")) and (marks := sum(p.marks for p in parts)) and (waves := waves_around(stats, profile)):
        more, seconds = mark
        strong = damage(loadout, {**stats, "Times": max(1, stats.get("Times", 0)) * (1 + more / 100)}, {**profile, "mark": None}, placed)
        one *= enemies.marked_gain(one, strong[0], 1 / marks, seconds, waves)
        crowd *= enemies.marked_gain(crowd / CROWD, strong[1] / CROWD, CROWD / sum(p.marks_group for p in parts), seconds, waves)
    return one, crowd, parts


def healing(loadout, stats, parts):
    """Health recovered per second."""
    get = lambda stat: stats.get(stat, 0)
    if get("Torture"):  # no other source heals
        return get("Torture")
    regeneration = get("HP Regeneration") / 11.25 + 1 / 9 if get("HP Regeneration") > 0 else 0
    stolen = min(10, sum(part.hits * max(0, min(100, 100 * weapon["lifeSteal"] + get("Life Steal"))) / 100
                         for (weapon, _), part in zip(loadout, parts)))
    return regeneration + stolen


def survival(loadout, stats, parts, profile):
    """Effective health in two parts: health and healing over a fight through armor, then what Dodge and Speed multiply.

    Healing counts in proportion to health: with little health, a strong hit kills before it can heal.
    """
    get = lambda stat: stats.get(stat, 0)
    rule = profile.get("health")
    armor = get("Armor")
    taken = 1 / (1 + armor / 15) if armor >= 0 else (15 - 2 * armor) / (15 - armor)
    avoided = 1 / (1 - min(cap(profile, "Dodge"), max(0, get("Dodge"))) / 100)
    if not profile.get("still"):  # standing still, Speed avoids no hit
        avoided *= 1 + tune.SPEED_EVASION_WEIGHT * clamp(get("Speed") / 100, tune.SPEED_LIMITS)
    held = sum(n for _, n in loadout)
    melee = sum(n for w, n in loadout if w["kind"] == "melee") / held if held else 0
    avoided *= 1 + tune.MELEE_RANGE_SAFETY * melee * clamp(get("Range") / 100, tune.MELEE_RANGE_LIMITS)
    if rule == "one hit":
        return 10, avoided
    if rule == "materials":
        return 10 / taken, avoided
    steal = [(w, SimpleNamespace(hits=p.hits)) for (w, _), p in zip(loadout, parts)]
    healed = 0 if rule == "no healing" else healing([(w, 1) for w, _ in steal], add(stats, *(
        {"Life Steal": profile["class_bonus"][c].get("Life Steal", 0)} for c in {c for w, _ in loadout for c in w["classes"]}
        if c in profile.get("class_bonus", {}))), parts)
    if get("Fruits") and rule != "no healing" and not get("Torture"):
        fruits = get("Fruits") + get("Trees") * tree_consumables(1, stats) + get("Garden") * structure_speed(stats) / GARDEN_SECONDS
        healed += fruits * consumable_heal(profile, get("Consumable Heal"))
    lost = (rule if isinstance(rule, int) else 0) + get("Self Damage")
    health = max(1, get("Max HP"))
    return max(1, health * (1 + tune.HEALING_SECONDS * (healed - lost) / (health + big_hit(get("Wave"))))) / taken, avoided


def tree_consumables(trees, stats):
    """Consumables per second that this many points of the tree statistic bring, when every tree is destroyed.

    A tree has one third of a chance to appear every 10 seconds for each point. The Endless factor lowers its drops.
    Source: pages "Trees" and "Endless Mode" of the Brotato Wiki.
    """
    chance = max(0, 1 + stats.get("Luck", 0) / 100) / (1 + endless_factor(stats.get("Wave", 0)))
    return trees / 3 / 10 * min(1, chance)


def consumable_heal(profile, more=0):
    """Health given by a consumable: 3, with the changes of the character and of the items."""
    return max(0, (3 + profile.get("consumable", 0) + more) * profile.get("consumable_factor", 1))


def cap(profile, stat):
    return profile.get("caps", {}).get(stat, CAPS.get(stat))


def score(loadout, raw, profile, placed=()):
    """Damage and survival count equally until wave 20, then toughness_weight applies.

    Both damage cases count equally, unless the character changes the crowds.
    """
    stats = final(raw, profile)
    single, crowd, parts = damage(loadout, stats, profile, placed)
    single, crowd = (d / (1 + stats.get("Enemy Health", 0) / 100) for d in (single, crowd))
    tough, avoided = map(math.log, survival(loadout, stats, parts, profile))
    tough -= math.log(1 + stats.get("Enemy Damage", 0) / 100)
    if profile.get("health") == "peaceful":  # no damage to compare: survival keeps its whole weight
        return tough + avoided
    weight = profile.get("crowd", 0.5)
    hurt = (1 - weight) * math.log(single) + weight * math.log(crowd)
    if mode.endless:
        return hurt + toughness_weight(stats["Wave"]) * tough + avoided
    share = damage_weight(stats["Wave"])
    return 2 * (share * hurt + (1 - share) * (tough + avoided))


def in_reach(loadout, raw, profile):
    stats = final(raw, profile)
    return all(reach(w, own_stats(w, stats, profile)) >= MIN_REACH[w["kind"]] for w, _ in loadout)


# ---------------------------------------------------------------- builds

class Change(list):
    """Copies of a starting weapon, [(weapon, copies)], that a late weapon replaces: held gives its copies at each wave."""

    def __init__(self, copies, late, held):
        super().__init__(copies)
        self.late, self.held = late, held


def late_of(build):
    """The late weapon that replaces copies during the run, as a list of one weapon, or an empty list."""
    copies = build["copies"]
    return [copies.late] if isinstance(copies, Change) else []


def change_weapon(first, late, slots, character):
    """A build that starts with a weapon and replaces it by a late one, as fast as the odds of the shop allow, or None."""
    import weapon_shop  # here, because weapon_shop also reads this file
    profile, entry = CHARACTERS[character], ENTRIES[character]
    low, high = profile.get("tiers", (1, 4))
    luck = profile.get("stats", {}).get("Luck", 0) * gain(profile, "Luck")
    counts = weapon_shop.gathered(first["name"], late["name"], slots, luck, profile.get("price", 1),
                                  tuple(sorted({"base", entry["set"], first["set"], late["set"]})), profile.get("kind"), low, high)
    held = {}
    for wave, (alone, _, new) in counts.items():
        # The method supposes more copies than these runs gather. Both runs get the same luck, so the share counts.
        if any(p["wave"] == wave for p in mode.points) and (n := min(slots, round(slots * new / alone))):
            held[wave] = n
    return Change([(first, slots)], late, held) if held else None


def share_out(copies, slots, total):
    """Fewer copies of each weapon, in the same proportions."""
    out = [(w, max(1, round(n * slots / total))) for w, n in copies]
    missing = slots - sum(n for _, n in out)
    return [(w, n + missing * (i == 0)) for i, (w, n) in enumerate(out)] if out[0][1] + missing > 0 else out


def loadout_at(copies, profile, point):
    """The weapons held at a checkpoint, with the tier that the character allows."""
    low, high = profile.get("tiers", (1, 4))
    tier = min(high, max(low, point["tier"]))
    if isinstance(copies, Change) and (n := copies.held.get(point["wave"])):
        (first, held), = copies
        copies = [(w, c) for w, c in ((first, held - n), (copies.late, n)) if c]
    slots, total = profile.get("weapons", 6), sum(n for _, n in copies)
    if isinstance(slots, tuple):
        slots = slots[mode.points.index(point)]
        copies = share_out(copies, slots, total)
    return [(read_weapon(weapon, tier), n) for weapon, n in copies]


def special_items(copies, character):
    """Items that change how the build works, and what they give: {name: stats}. One copy of each can be bought."""
    profile, entry = CHARACTERS[character], ENTRIES[character]
    if profile.get("pets"):
        names = [i["name"] for i in DATA["items"] if "pet" in i and i["set"] in ("base", entry["set"])
                 and i["name"] != "Ratzilla"]
    elif any(read_weapon(w, 4)["kind"] == "ranged" for w, _ in copies):
        names = SPECIAL_ITEMS
    else:
        return {}
    return {n: item_stats(ITEMS[n], profile).stats for n in names
            if n not in entry["banned"]["items"] and not set(ITEMS[n]["tags"]) & set(entry["banned"]["groups"])}


def evaluate(copies, character, without=()):
    """Play the run with these weapons: [(weapon, copies), ...].

    Each time, the most useful tier II upgrade is added. From the second phase, a special item can replace
    several upgrades. Upgrades and items carry over to the next phase.
    """
    profile, never = CHARACTERS[character], ENTRIES[character]["banned"]["upgrades"]
    upgrades = {s: v for s, v in UPGRADES.items() if gain(profile, s) and s not in {*never, *without, *profile.get("useless", ())}}
    bought, runs, last, special, offered = {}, [], 0, {}, special_items(copies, character)
    for point in mode.points:
        loadout = loadout_at(copies, profile, point)
        before = dict(bought)
        stats = add(start_stats(profile, loadout, point["wave"]), {s: n * upgrades[s] for s, n in bought.items()}, *special.values())
        left = budget(profile, point) - sum(bought.values()) - SPECIAL_COST * len(special)
        while left > 0:
            if "Range" in upgrades and not in_reach(loadout, stats, profile) and profile.get("health") != "peaceful":
                best = "Range"
            else:
                now = score(loadout, stats, profile)
                gains = {s: score(loadout, add(stats, {s: v}), profile) - now for s, v in upgrades.items()}
                # An effect such as "1 for every 3" can need two upgrades to show.
                best = max(gains, key=gains.get)
                last = gains[best]
                if runs and left >= SPECIAL_COST and (waiting := [n for n in offered if n not in special]):
                    worth = {n: (score(loadout, add(stats, offered[n]), profile) - now) / SPECIAL_COST for n in waiting}
                    if worth[name := max(worth, key=worth.get)] > last:
                        special[name], left = offered[name], left - SPECIAL_COST
                        stats = add(stats, offered[name])
                        continue
            left -= 1
            stats = add(stats, {best: upgrades[best]})
            bought[best] = bought.get(best, 0) + 1
        added = {s: n - before.get(s, 0) for s, n in bought.items() if n > before.get(s, 0)}
        runs.append({"loadout": loadout, "raw": stats, "stats": final(stats, profile), "bought": dict(bought), "special": dict(special),
                     "added": added, "gain": last, "score": score(loadout, stats, profile)})
    return {"copies": copies, "runs": runs, "score": sum(r["score"] for r in runs[-mode.measured:]) / mode.measured}


def usable(weapon, profile, own_set):
    """Can the character hold this weapon from the first waves, without another expansion?"""
    low, high = profile.get("tiers", (1, 4))
    first = min(int(t) for t in weapon["tiers"])
    return (weapon["set"] in ("base", own_set) and first <= max(1, low)
            and profile.get("kind") in (None, read_weapon(weapon, 1)["kind"]))


def allowed(weapon, other, own_set):
    """A weapon can join or replace another one: same kind, a shared class, no extra expansion."""
    kinds = [read_weapon(w, 4)["kind"] for w in (weapon, other)]
    return (other["name"] != weapon["name"] and other["set"] in ("base", own_set, weapon["set"])
            and kinds[0] == kinds[1] and set(other["classes"]) & set(weapon["classes"]))


def same_weapons(character):
    """Copies of one starting weapon, and the mixes with a second weapon that score clearly higher."""
    profile, entry = CHARACTERS[character], ENTRIES[character]
    slots = slot_count(profile)
    starts = [WEAPONS[n] for n in entry["startingWeapons"]]
    if mate := profile.get("companion"):  # its other copies are almost free for this character
        return [evaluate([(w, slots - n), (WEAPONS[mate], n)], character) for w in starts for n in range(1, slots - 1)]
    alone = {w["name"]: evaluate([(w, slots)], character) for w in starts}
    out = list(alone.values())
    if slots == 1:
        return out
    low, high = profile.get("tiers", (1, 4))
    for weapon in starts:
        for other in DATA["weapons"]:
            # The late weapon can come from any expansion: the choice is made again for a reader who leaves one out.
            if low < min(int(t) for t in other["tiers"]) <= high and allowed(weapon, {**other, "set": "base"}, entry["set"]):
                if plan := change_weapon(weapon, other, slots, character):
                    build = evaluate(plan, character)
                    if build["score"] > alone[weapon["name"]]["score"] + MIX_GAIN:
                        out.append(build)
    # With fewer than three starting weapons outside the other expansions, every mix is a candidate.
    least = MIX_GAIN if sum(w["set"] in ("base", entry["set"]) for w in starts) >= 3 else -math.inf
    for weapon in sorted(starts, key=lambda w: -alone[w["name"]]["score"])[:MIX_STARTS]:
        for other in DATA["weapons"]:
            if min(int(t) for t in other["tiers"]) > low or not allowed(weapon, other, entry["set"]):
                continue
            for n in sorted({slots - 1, round(slots * 2 / 3), slots // 2}):
                mix = evaluate([(weapon, n), (other, slots - n)], character)
                if mix["score"] > alone[weapon["name"]]["score"] + least:
                    out.append(mix)
    return out


def halves(character):
    """Three copies of a melee weapon and three of a ranged weapon. One of them is the starting weapon."""
    entry = ENTRIES[character]
    kinds = {"melee": [], "ranged": []}
    for name in entry["startingWeapons"]:
        kinds[read_weapon(WEAPONS[name], 1)["kind"]].append(WEAPONS[name])
    return [evaluate([(a, 3), (b, 3)], character) for a in kinds["melee"] for b in kinds["ranged"]]


def different_weapons(character, own_only=False):
    """Three groups of six different weapons. A group starts from a starting weapon and adds the best partner each time."""
    profile, entry = CHARACTERS[character], ENTRIES[character]
    pool = [w for w in DATA["weapons"] if usable(w, profile, entry["set"])]
    builds, used = [], set()
    for _ in range(3):
        groups = []
        for name in entry["startingWeapons"]:
            if name in used or (own_only and WEAPONS[name]["set"] not in ("base", entry["set"])):
                continue
            raw = {s: n * UPGRADES[s] for s, n in evaluate([(WEAPONS[name], 6)], character)["runs"][-1]["bought"].items()}
            group = [WEAPONS[name]]
            while len(group) < 6:
                tries = []
                for other in pool:
                    if other in group or other["name"] in used:
                        continue
                    loadout = [(read_weapon(w, 4), 1) for w in (*group, other)]
                    stats = add(start_stats(profile, loadout, mode.points[-1]["wave"]), raw)
                    tries.append((score(loadout, stats, profile), other["name"]))
                group.append(WEAPONS[max(tries)[1]])
            groups.append(evaluate([(w, 1) for w in group], character))
        best = max(groups, key=lambda b: b["score"])
        builds.append(best)
        used |= {w["name"] for w, _ in best["copies"]}
    return builds


def shop_weapons(character):
    """The six best weapons to look for with each damage stat, when every shop replaces the weapons."""
    profile, entry = CHARACTERS[character], ENTRIES[character]
    pool = [w for w in DATA["weapons"] if w["set"] in ("base", entry["set"])]
    builds = []
    for stat in ALL_DAMAGE[1:]:
        alone = [evaluate([(w, 6)], character) for w in pool if stat in read_weapon(w, 4)["scaling"]]
        best = sorted(alone, key=lambda b: -b["score"])[:6]
        builds.append({**evaluate([(b["copies"][0][0], 1) for b in best], character), "focus": stat})
    return builds


def without_weapons(character):
    """Characters without weapons: each build protects itself with other stats."""
    builds, without = [], []
    for _ in range(3):
        build = evaluate([], character, tuple(without))
        bought = build["runs"][-1]["bought"]
        guard = max((s for s in bought if s in DEFENSE), key=bought.get)
        builds.append({**build, "focus": guard})
        without.append(guard)
    return builds


def strength(build, best):
    """Damage multiplied by survival, in percent of the best build."""
    return round(100 * math.exp(build["score"] - best["score"]))


def choose(builds, mate=None, count=3):
    """The best builds, from the strongest to the weakest, each with weapons that the others do not use.

    When the last one is clearly weaker, it may share one weapon with one other build.
    The weapon that the character receives at the start (mate) does not count.
    """
    ranked = sorted(builds, key=lambda b: -b["score"])
    names = lambda build: {w["name"] for w in [*(w for w, _ in build["copies"]), *late_of(build)]} - {mate}
    chosen, used = [], set()
    for build in ranked:
        if len(chosen) < count and not names(build) & used:
            chosen.append(build)
            used |= names(build)
    if len(chosen) == count and strength(chosen[-1], chosen[0]) >= WEAK_THIRD:
        return chosen
    others = chosen[:count - 1]
    mains = {b["copies"][0][0]["name"] for b in others}
    for build in ranked:
        shared = [len(names(build) & names(b)) for b in others]
        if build in others or build["copies"][0][0]["name"] in mains or sum(shared) > 1:
            continue
        if len(chosen) < count or build["score"] > chosen[-1]["score"] + MIX_GAIN:
            return sorted([*others, {**build, "shares": sum(shared) == 1}], key=lambda b: -b["score"])
        break
    if len(chosen) < count:  # too few weapons for three separate builds
        rest = [b for b in ranked if all(names(b) != names(c) for c in chosen)][:count - len(chosen)]
        return sorted(chosen + [{**b, "shares": True} for b in rest], key=lambda b: -b["score"])
    return chosen


# ---------------------------------------------------------------- items

WEAPON_LIMITS = {
    "Boomerang": "The Boomerang throws at its normal attack rate and hits one enemy per throw. Piercing makes it stronger against groups. The hits on the way back are not counted.",
    "Flail": "The attack rate of the Flail is an estimate, because its animation differs from the other weapons.",
    "Whip": "The attack rate of the Whip is an estimate, because its animation differs from the other weapons."}

EFFECT = re.compile(r"^([+-]\d+)%? ([A-Z][A-Za-z ]+)$")
GROWTH = re.compile(r"^([+-]\d+)%? ([A-Z][A-Za-z ]+) (at the end of a wave|when you level up)$")


def bought():
    """Wave where the items that grow, and those that change the experience, are bought: 14, or 20 in Endless."""
    return LAST_NORMAL if mode.endless else CHECKPOINTS[1]["wave"]


def growth(effect, profile):
    """What a growing item gives at the last wave measured: (stat, value) or None."""
    found = GROWTH.match(effect)
    if not found or found[2] not in UPGRADES:
        return None
    last = mode.points[-1]["wave"]
    times = last - bought() if "wave" in found[3] else level(last, profile) - level(bought(), profile)
    return found[2], int(found[1]) * times


def seconds_of(wave):
    """Length of a wave. Source: page "Waves" of the Brotato Wiki. The waves after wave 20 are supposed to last 60 seconds."""
    return 90 if wave == LAST_NORMAL else min(60, 15 + 5 * wave)


def average_climb(step, every, wave):
    """Average over a wave of a bonus that rises by one step at regular times."""
    times = seconds_of(wave) // every
    return step * every * sum(range(times)) / (times * every)


def experience(profile, percent, start, end):
    """Levels gained or lost between two waves with this change to XP Gain. The changes of XP Gain add up."""
    own = profile.get("xp_gain", 0)
    earned = lambda wave: sum((n + 3) ** 2 if n < LAST_NORMAL else
                              (LAST_NORMAL + 2) ** 2 * material_chance(n + 1) / material_chance(LAST_NORMAL) for n in range(wave))
    def reached(total):
        steps = 0
        while total >= (steps + 3) ** 2:
            total -= (steps + 3) ** 2
            steps += 1
        return steps + total / (steps + 3) ** 2
    before = profile.get("xp", 1) * earned(end)
    more = profile.get("xp", 1) * (earned(end) - earned(start)) * percent / (100 + own)
    return reached(max(0, before + more)) - reached(before)


# Effects that can only help, and that the calculation cannot measure. The item is then worth at least its other effects.
BENEFITS = re.compile(
    r"^\+\d+% (Explosion Size|materials dropped.*)$|^Fog visibility increases|chance to (instantly attract|heal \d+ HP|double the value)"
    r"|^\+.* while standing still$|^\+\d+ Structure Range$|^\+\d+% damage against|^HP Regeneration is doubled"
    r"|^Projectiles get \+1 piercing on critical|^Burning (activates 20% faster|spreads)"
    r"|^-\d+% (Reroll|Items) Price$|^\+10% Speed for 3 seconds|^\+1 HP Regeneration until the end|^\+1% Attack Speed every 1 seconds|^Bonus is lost"
    r"|^\+20% Damage for 2 seconds|dodging their attack$|^Consumables have a 50% chance to explode|^Every ranged weapon's 5th"
    r"|for every fossil item equipped$|^\+1 Max HP for every 80 Materials|^\+3% chance of finding an extra Pearl|^33% chance to shoot 8 spines"
    r"|^Evolved .* charmed instead of dying$|^\+5% XP Gain at the end of a wave$")
# Drawbacks or benefits that end after one wave, and effects that change nothing once the weapons are at tier IV.
SHORT = re.compile(r"during the next wave$|at the beginning of the next wave$|^Start the next wave with 1 HP$"
                   r"|^Weapons can no longer be upgraded|^-?\+?-\d+% pickup range$|^\+\d+% pickup range$")
FOR_EVERY = re.compile(r"^([+-]\d+)%? ([A-Z][A-Za-z ]+) for every (?:permanent )?(-?\d+)%? ([A-Z][A-Za-z ]+) you have$")
FOR_WEAPONS = re.compile(r"^([+-]\d+)%? ([A-Z][A-Za-z ]+) for every different weapon you have$")
CLIMB = re.compile(r"^([+-]\d+)%? ([A-Z][A-Za-z ]+) every (\d+) seconds until the end of the wave$")
# Effects with their own place in the calculation: (text, name of the stat, value when the text gives none).
NAMED = [(r"^Your structures can crit$", "Structure Crit", 1), (r"^Increases the attack speed of your structures by .*\((\d+)% Attack Speed\)", "Improved Tools", None),
         (r"^([+-]\d+)% Structure attack speed$", "Structure Speed", None), (r"^([+-]\d+)% Explosion Damage$", "Explosion Damage", None),
         (r"^\+0\.5x Critical Damage Multiplier$", "Crit Damage", 50),
         (r"^Weapon and pet damage additionally scales with (\d+)% Engineering$", "Engineering Share", None),
         (r"^Weapon and pet damage additionally scales with (\d+)% Elemental Damage$", "Elemental Damage Share", None),
         (r"^Projectiles pierce through (\d+) additional", "Pierce", None), (r"^Your projectiles gain \+(\d+) bounce", "Bounce", None),
         (r"^([+-]\d+)% Piercing Damage", "Piercing Damage", None), (r"^Attacks have a 25% chance to deal 3x1 \(100% Elemental Damage\) burning", "Scared Sausage", 1),
         (r"^([+-]\d+)% Enemy health$", "Enemy Health", None), (r"^([+-]\d+)% Enemy damage$", "Enemy Damage", None),
         (r"^([+-]\d+) HP recovered from consumables$", "Consumable Heal", None), (r"^More trees spawn$", "Trees", 1),
         (r"^Spawns a garden that creates a fruit", "Garden", 1), (r"^([+-]\d+) Knockback$", "Knockback", None),
         (r"^([+-]\d+)% XP Gain$", "XP Gain", None), (r"^You take (\d+) damage per second", "Self Damage", None),
         (r"^Restore (\d+) HP per second\. Cannot heal any other way", "Torture", None), (r"^Dodge is capped at (\d+)%$", "Dodge Cap", None),
         (r"^\+(\d+) Weapon Slot$", "Weapon Slot", None),
         (r"^Weapons have a minimum cooldown of 0\.75 seconds", "Shortest Pause", 75)]
STRUCTURE_STATS = {"Structure Crit", "Improved Tools", "Structure Speed", "Structures"}
CONSUMABLE_STATS = {"Consumable Heal", "Trees", "Garden"}


def named(effect):
    """Effect with its own place in the calculation: (stat, value) or None."""
    for pattern, stat, value in NAMED:
        if found := re.match(pattern, effect):
            return stat, int(found[1]) if value is None else value
    return None


def item_stats(item, profile, loose=False, grow=True):
    """What an item gives, or None when an effect that can harm is outside the method.

    stats: values added. placed: turrets, traps, mines and helpers. rules: stats that depend on others.
    partial: True when a benefit is left out. With loose, every unknown effect is left out.
    Without grow, the effects repeated at each wave or level are left out.
    """
    given = SimpleNamespace(stats={}, placed=[], rules=[], partial=False)
    known = given.stats
    if profile.get("pets") and "pet" in item:
        known[item["name"]] = 1
        return given
    if "helpers" in item:
        given.placed += item["helpers"]
        return given
    for effect in item["effects"]:
        found = EFFECT.match(effect)
        if found and found[2] in UPGRADES:
            known[found[2]] = known.get(found[2], 0) + int(found[1])
        elif part := named(effect):
            known[part[0]] = known.get(part[0], 0) + part[1]
        elif climb := CLIMB.match(effect) if "Bonus is lost when taking damage" not in item["effects"] else None:
            known[climb[2]] = known.get(climb[2], 0) + average_climb(int(climb[1]), int(climb[3]), mode.points[-1]["wave"])
        elif grown := grow and growth(effect, profile):
            known[grown[0]] = known.get(grown[0], 0) + grown[1]
        elif "spawn" in item and "pawns" in effect:
            given.placed.append(item["spawn"])
        elif "pet" in item and "pawns" in effect:  # its secondary attacks and effects are left out
            given.placed.append({"critFactor": 1.5, **item["pet"]})
            given.partial = given.partial or item["name"] in ("Bonk Dog", "Catling Gun", "Hungry Hungry Dinosaur", "Mosquitor")
        elif (rule := FOR_EVERY.match(effect)) and rule[2] in UPGRADES and rule[4] in {*UPGRADES, "Knockback", "Structure"}:
            given.rules.append((rule[2], int(rule[1]), rule[4], int(rule[3])))
            if rule[4] == "Structure":
                known["Structures"] = 0
        elif (rule := FOR_WEAPONS.match(effect)) and rule[2] in UPGRADES:
            given.rules.append((rule[2], int(rule[1]), None, 1))
        elif effect.startswith("A random weapon is upgraded when entering a shop"):
            if not mode.endless and profile.get("tiers", (1, 4))[1] > 2:
                return given if loose else None  # it upgrades the weapons, which the calculation already takes to tier IV
            known["Armor"] = known.get("Armor", 0) + 2 * (mode.points[-1]["wave"] - bought())
        elif loose or BENEFITS.search(effect):
            given.partial = True
        elif not SHORT.search(effect):
            return None
    return given


def slowed_burn(item, loadout, profile):
    """Frozen Heart slows the burning: its value is unknown for a build that burns the enemies."""
    return "Burning activates -100% slower" in item["effects"] and (
        any("burn" in w for w, _ in loadout) or {"Scared Sausage"} & set(profile.get("items", ())) or "explosion_burn" in profile)


def item_value(item, build, profile, placed=(), loose=False):
    """Gain of an item at the last checkpoint, or None when an effect is outside the method.

    placed holds the structures already bought, for the items that make them stronger.
    """
    given = item_stats(item, profile, loose)
    if given is None:
        return None
    known, others, run = {}, 0, build["runs"][-1]
    loadout, added, raw = run["loadout"], dict(given.stats), run["raw"]
    changed = profile
    if not loose:
        if added.get("Self Damage"):  # never for a character that one hit or a few seconds would kill
            parts = damage(loadout, run["stats"], profile)[2]
            if profile.get("health") or healing(loadout, run["stats"], parts) < 1 + added["Self Damage"]:
                return None
        if "Torture" in added and profile.get("heal_damage") or slowed_burn(item, loadout, profile):
            return None
    if limit := added.pop("Dodge Cap", 0):
        if cap(profile, "Dodge") != CAPS["Dodge"]:
            return None
        changed = {**profile, "caps": {**profile.get("caps", {}), "Dodge": limit}}
    if given.rules:
        now = final(add(raw, added), changed)
        now["Structure"] = len(placed) + sum(n for w, n in loadout if "spawn" in w) + sum("spawn" in ITEMS.get(n, {}) for n in profile.get("items", ()))
        added = add(added, *({stat: amount * (len(loadout) if source is None else max(0, int(now.get(source, 0) / every)))}
                             for stat, amount, source, every in given.rules))
    if slots := added.pop("Weapon Slot", 0):  # one more copy of the main weapon
        loadout = [(w, n + slots * (i == 0)) for i, (w, n) in enumerate(loadout)]
    if percent := added.pop("XP Gain", 0):
        others += experience(profile, percent, bought(), mode.points[-1]["wave"]) * profile.get("level_gain", 1) * run["gain"]
    if CONSUMABLE_STATS & added.keys():  # the consumables of the trees, which the builds leave out
        raw = add(raw, {"Fruits": tree_consumables(1.5 + profile["trees"], run["stats"])})
    for stat, value in added.items():
        if stat == "Harvesting" and mode.endless:  # falls by 20% after each wave from wave 20
            continue
        if stat in OTHER_STATS and not any(stat == rule[2] for rule in profile.get("per", ())):
            others += OTHER_STAT_WEIGHT * run["gain"] * value * gain(profile, stat) / UPGRADES[stat]
        else:
            known[stat] = value
    if not loose and "Range" not in run["bought"] and added.get("Range", 0) < 0 and profile.get("health") != "peaceful" \
            and in_reach(run["loadout"], run["raw"], profile) and not in_reach(run["loadout"], add(run["raw"], added), profile):
        return None  # the weapons would no longer reach the enemies
    before = score(run["loadout"], raw, profile, placed) if placed or raw is not run["raw"] else run["score"]
    return score(loadout, add(raw, known), changed, [*placed, *given.placed]) - before + others


def belt_gain(build, profile, foe):
    """Giant Belt: a critical hit also removes 10% of the current health of an ordinary enemy.

    The enemy then loses health at the rate D + B × health, instead of D. An attack is still needed to kill it.
    """
    run = build["runs"][-1]
    wave = run["raw"]["Wave"]
    single, _, parts = damage(run["loadout"], run["stats"], profile)
    hits = sum(p.hits for p in parts)
    share = 0.1 * belt_effect(wave) * sum(p.hits * p.chance for p in parts)
    if not share or profile.get("health") == "peaceful":
        return 0
    life = enemy(foe, wave)[0]
    before, after = life / single, math.log(1 + share * life / single) / share
    return math.log(max(before, 1 / hits) / max(after, 1 / hits))


def tardigrade_gain(build, profile, foe):
    """Tardigrade: one more hit taken. Health already counts armor here, and Dodge applies apart."""
    run = build["runs"][-1]
    wave = run["raw"]["Wave"]
    parts = damage(run["loadout"], run["stats"], profile)[2]
    hits = math.ceil(survival(run["loadout"], run["stats"], parts, profile)[0] / enemy(foe, wave)[1])
    weight = 1 if profile.get("health") == "peaceful" else toughness_weight(wave)
    return weight * math.log((hits + 1) / hits)


ENEMY_ITEMS = {"Giant Belt": belt_gain, "Tardigrade": tardigrade_gain}   # their value depends on the enemy


def upgrade_price():
    """Materials that a tier II upgrade is worth: median of the items that only change stats, at their base price."""
    prices = []
    for item in DATA["items"]:
        effects = [EFFECT.match(e) for e in item["effects"]]
        if number(item["price"]) and all(e and e[2] in UPGRADES for e in effects):
            worth = sum(int(e[1]) / UPGRADES[e[2]] for e in effects)
            if worth > 0:
                prices.append(number(item["price"]) / worth)
    return median(prices)


def hurts_itself(build, character):
    """Does the character lose health every second? Each loss breaks one protection of Tardigrade."""
    held = [WEAPONS[w["name"]] for w, _ in build["copies"]] + [WEAPONS[n] for n in late_weapon(build, character)]
    owned = [ITEMS[n] for n in (*CHARACTERS[character].get("items", ()), *build["runs"][-1]["special"]) if n in ITEMS]
    return any(re.search(r"You take \d+ damage per second", text)
               for source in (ENTRIES[character], *held, *owned) for text in [*source.get("effects", ()), source.get("special") or ""])


def enemy_item(item, build, character):
    """Lowest value of an item whose effect depends on the enemy, or None when it is not worth its price.

    Against each of the three enemies, it must add more than the tier II upgrades of the same price.
    """
    values = [ENEMY_ITEMS[item["name"]](build, CHARACTERS[character], foe) for foe in ENEMIES]
    least = number(item["price"]) / UPGRADE_PRICE * build["runs"][-1]["gain"]
    return min(values) if min(values) > max(least, 0) else None


UPGRADE_PRICE = upgrade_price()


def tardigrade_advice(build, character):
    """What to say of Tardigrade outside the lists of items: "avoid", "buy" or nothing.

    Almost every build of Endless buys it, so a common note replaces it among the key items of this mode.
    """
    banned, item = ENTRIES[character]["banned"], ITEMS["Tardigrade"]
    if item["name"] in banned["items"] or set(item["tags"]) & set(banned["groups"]):
        return None
    if hurts_itself(build, character):
        return "avoid"
    return "buy" if mode.endless and enemy_item(item, build, character) else None


def places_structure(item):
    return "Structure" in item["tags"] and any("pawns" in e for e in item["effects"])


def pick_items(build, character):
    """Lists of items. The items that strengthen structures are judged with the structures that the first lists recommend."""
    lists, _ = rank_items(build, character, ())
    placed = [ITEMS[n]["spawn"] for n in lists["core"] + lists["good"] if "spawn" in ITEMS[n]]
    return rank_items(build, character, placed)


judged = {}   # the same weapons can come back in the builds without the expansions


def simulated_items(build, character):
    """Lists of items of a Danger 5 build, from simulated runs: (lists, items to avoid)."""
    import simulate  # here, because simulate also reads this file
    profile, special = CHARACTERS[character], list(build["runs"][-1]["special"])
    key = character, tuple((w["name"], n) for w, n in build["copies"]), tuple(w["name"] for w in late_of(build))
    if key not in judged:
        judged[key] = simulate.judge(build["copies"], character)
    found = judged[key]
    core, good, favored = list(found.core), list(found.good), list(found.favored)
    income, tagged, more, measured = found.economy, found.tagged, found.more, found.measured
    if hurts_itself(build, character):  # each loss of health breaks one protection
        core, good, favored, tagged, more = ([n for n in names if n != "Tardigrade"] for names in (core, good, favored, tagged, more))
    if "Tardigrade" in core + good + favored:
        core, good, favored, income, tagged, more = ([n for n in names if not any("You take" in e for e in ITEMS[n]["effects"])]
                                        for names in (core, good, favored, income, tagged, more))
        measured = [m for m in measured if not any("You take" in e for e in ITEMS[m.name]["effects"])]
    if wanted := profile.get("wanted_tag"):
        entry = ENTRIES[character]
        pets = [i for i in DATA["items"] if wanted in i["tags"] and i["set"] in ("base", entry["set"]) and number(i["price"])
                and i["name"] not in entry["banned"]["items"]]
        core = [i["name"] for i in sorted(pets, key=lambda i: number(i["price"]))][:6] + [n for n in core if wanted not in ITEMS[n]["tags"]][:2]
    core = list(dict.fromkeys(special + core))
    good = [n for n in good if n not in core]
    return {"core": core, "good": good, "favored": [n for n in favored if n not in core + good],
            "tagged": [n for n in tagged if n not in core + good], "more": [n for n in more if n not in core + good + favored],
            "measured": [m for m in measured if m.name != "Tardigrade" or not hurts_itself(build, character)],
            "economy": [n for n in income if n not in core + good]}, [n for n in found.avoid if n not in core + good]


def rank_items(build, character, placed):
    entry, profile = ENTRIES[character], CHARACTERS[character]
    banned, own_set, wanted = entry["banned"], entry["set"], profile.get("wanted_tag")
    core, good, avoid, favored, more, measured, special = [], [], [], [], [], [], list(build["runs"][-1]["special"])
    others = sorted({i["set"] for i in DATA["items"]} - {"base", own_set})  # only measured, see offered_items in simulate.py
    for item_set, n_core, n_good, n_avoid in (("base", 5, 4, 3), (own_set, 2, 2, 0), *((s, 0, 0, 0) for s in others)):
        if item_set == "base" and core:
            continue
        rated = []
        for item in DATA["items"]:
            if (item["set"] != item_set or number(item["price"]) == 0 or item["name"] in banned["items"] + special
                    or set(item["tags"]) & set(banned["groups"]) or (profile.get("builder_turret") and places_structure(item))):
                continue
            if item["name"] == "Tardigrade" and (mode.endless or hurts_itself(build, character)):  # see tardigrade_advice
                continue
            if item["name"] in ENEMY_ITEMS:
                value = enemy_item(item, build, character)
            else:
                given = item_stats(item, profile)
                value = None if given is None else item_value(item, build, profile, placed if STRUCTURE_STATS & given.stats.keys() else ())
                if any("You take" in e for e in item["effects"]) and (mode.endless or hurts_itself(build, character)):
                    continue  # breaks the protection of Tardigrade, which Endless recommends to almost every build
                kind = UNKNOWN if value is None else AT_LEAST if given.partial else EXACT
                measured.append(SimpleNamespace(name=item["name"], gain=(value or 0) / max(1e-9, build["runs"][-1]["gain"]),
                                                price=number(item["price"]) / UPGRADE_PRICE, kind=kind, income=False))
                if item_set in others:
                    continue
                if value is not None and given.partial and value <= 0:  # the benefit left out could be worth more
                    continue
            if any(f"+{n}" in e and stat in e for stat in profile.get("useless", ()) for n in range(1, 10) for e in item["effects"][:1]):
                continue
            if value is not None:
                rated.append((value, number(item["price"]), item["name"]))
                if value > 0 and set(entry["tags"]) & set(item["tags"]):
                    favored.append((value / number(item["price"]), item["name"]))
        useful = [r for r in rated if r[0] > 1e-6]
        first = sorted(useful, key=lambda r: -r[0] / r[1])[:n_core]
        core += [r[2] for r in first]
        good += [r[2] for r in sorted((r for r in useful if r not in first), key=lambda r: -r[0])[:n_good]]
        more += useful
        avoid += [r[2] for r in sorted(rated)[:n_avoid] if r[0] < 0]
    if "Tardigrade" in core + good + avoid:
        core, good = ([n for n in names if not any("You take" in e for e in ITEMS[n]["effects"])] for names in (core, good))
        favored, more = ([f for f in found if not any("You take" in e for e in ITEMS[f[-1]]["effects"])] for found in (favored, more))
    if wanted:
        pets = [i for i in DATA["items"] if wanted in i["tags"] and i["set"] in ("base", own_set) and number(i["price"])
                and i["name"] not in banned["items"]]
        core = [i["name"] for i in sorted(pets, key=lambda i: number(i["price"]))][:6] + core[:3]
    core = list(dict.fromkeys(special + core))
    good = [name for name in dict.fromkeys(good) if name not in core]
    favored = [n for _, n in sorted(favored, reverse=True) if n not in core + good]
    more = [r[2] for r in sorted(more, key=lambda r: -r[0]) if r[2] not in core + good + favored[:4]]
    tagged = [n for n in more if n in favored][:tune.MORE_ITEMS]
    return {"core": core, "good": good, "favored": favored[:4], "tagged": tagged, "measured": measured,
            "more": [n for n in more if n not in tagged][:tune.MORE_ITEMS]}, avoid


# ---------------------------------------------------------------- texts

PLURALS = {"Scissors": "Scissors", "Knife": "Knives", "Sharp Tooth": "Sharp Teeth",
           "Flaming Brass Knuckles": "Flaming Brass Knuckles"}


def plural(name):
    if name in PLURALS:
        return PLURALS[name]
    if re.search("(s|sh|ch|x)$", name):
        return name + "es"
    return name[:-1] + "ves" if name.endswith("lf") else name + "s"


def join(names):
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


COUNTS = {1: "One", 5: "Five", 6: "Six", 8: "Eight", 12: "Twelve", 16: "Sixteen", 24: "Twenty-four"}


def build_name(build, profile):
    names = [w["name"] for w, _ in build["copies"]]
    if "focus" in build:
        bought = build["runs"][-1]["bought"]
        attack = max((s for s in bought if s not in DEFENSE), key=bought.get)
        return f"{build['focus']} upgrades" if names else f"{attack} and {build['focus']}"
    if len(names) > 2:
        return f"{names[0]} and five others"
    held = sum(n for _, n in build["copies"])
    if len(names) == 2:
        return join([plural(n) if count > 1 else n for n, (_, count) in zip(names, build["copies"])])
    if late := late_of(build):
        most = max(build["copies"].held.values())
        return f"{COUNTS[held]} {plural(names[0])}, then {plural(late[0]['name']) if most > 1 else late[0]['name']}"
    return names[0] if held == 1 else f"{COUNTS[held]} {plural(names[0])}"


def late_weapon(build, character):
    """A weapon found late that beats the ones held, with the upgrades already bought."""
    if late := late_of(build):
        return [late[0]["name"]]
    profile, entry, late = CHARACTERS[character], ENTRIES[character], build["runs"][-1]
    if profile.get("loadout") or profile.get("companion") or not build["copies"] or isinstance(profile.get("weapons"), tuple) and "free_slot_xp" not in profile:
        return []
    held, slots = {w["name"] for w, _ in build["copies"]}, sum(n for _, n in build["copies"])
    high, found = profile.get("tiers", (1, 4))[1], []
    for other in DATA["weapons"]:
        if (other["name"] in held or other["name"] in entry["startingWeapons"] or min(map(int, other["tiers"])) > high
                or not allowed(build["copies"][0][0], other, entry["set"])):
            continue
        swapped = [(read_weapon(other, high), slots)]
        stats = add(start_stats(profile, swapped, mode.points[-1]["wave"]), {s: n * UPGRADES[s] for s, n in late["bought"].items()},
                    *late["special"].values())
        if in_reach(swapped, stats, profile) and (value := score(swapped, stats, profile)) > late["score"]:
            found.append((value, other["name"]))
    return [max(found)[1]] if found else []


def steps(build, character, later, phase):
    """What to do in each of the three phases: [(action, what), ...], in a few words."""
    profile, entry = CHARACTERS[character], ENTRIES[character]
    weapons, choice = build["copies"], profile.get("loadout")
    slots = profile.get("weapons", 6)
    low, high = profile.get("tiers", (1, 4))
    harvest = gain(profile, "Harvesting") > 0 and "Harvesting" not in entry["banned"]["upgrades"]
    main = weapons[0][0]["name"] if weapons else ""
    if "Choose 1 additional starting weapon" in entry["effects"] and weapons:
        partner = weapons[1][0]["name"] if len(weapons) > 1 and weapons[1][0]["name"] in entry["startingWeapons"] else ""
        main = f"{main} and {partner}" if partner else f"two {plural(main)}"
    if not weapons:
        first = [("Buy", "items from the first shop, this character holds no weapon")]
    elif choice == "shop":
        first = [("Start", entry["startingWeapons"][0]), ("Buy", f"the best {build['focus']} weapons of each shop")]
    elif slots == 1:
        first = [("Start", main), ("Merge", "the weapon into higher tiers as soon as possible")]
    elif choice == "different":
        first = [("Start", main), ("Buy", "6 different weapons first")]
    elif character == "Survivor":
        first = [("Start", main), ("Find", "weapons in crates, the shop sells none")]
    elif isinstance(slots, tuple) and "free_slot_xp" not in profile:
        first = [("Start", main), ("Buy", "a weapon for each new slot")]
    else:
        first = [("Start", main), ("Buy", f"{slots[0] if isinstance(slots, tuple) else sum(n for _, n in weapons)} weapons first")]
    if profile.get("level_gain") == 0:
        first.append(("Items", "with " + join(phase[0][:2] + ["Harvesting"] * harvest)))
    else:
        first.append(("Stats", ", ".join(["Harvesting early"] * harvest + phase[0][:2])))
    add_stats = [[("Stats", ", ".join(more[:4]))] if more else [] for more in phase]
    middle = [("Any weapon", "take " + join(shared))] if (shared := build.get("shared")) else []
    if special := list(build["runs"][-1]["special"]):
        middle.append(("Buy", join(special)))
    if weapons and choice != "shop" and slots != 1:
        middle.append(("Merge", "copies into tier II, the highest tier here, with every slot filled") if high == 2
                      else ("Replace", "a weapon only with a higher tier or a better different one") if choice == "different"
                      else ("Merge", f"copies into higher tiers, with {'one slot free' if 'free_slot_xp' in profile else 'every slot filled'}"))
    middle.append(("Prepare", "elites or hordes in 3 waves between 11 and 18"))
    replace = [("Replace", f"{'the weapon' if slots == 1 else 'copies'} with {later[0] if slots == 1 else plural(later[0])}")] if later else []
    changes = [[], [], []]   # copies of the late weapon of the build, at each phase
    if late := late_of(build):
        replace, before = [], 0
        for i, point in enumerate(mode.points[-mode.measured:]):
            if (n := weapons.held.get(point["wave"], 0)) > before:
                what = "a copy" if n == 1 else f"{n} copies"
                changes[i] = [("Replace", f"{what} with {late[0]['name'] if n == 1 else plural(late[0]['name'])} by wave {point['wave']}, if the shop offers {'it' if n == 1 else 'them'}")]
                before = n
    tip = [("Note", profile["tip"])] if "tip" in profile else []
    if mode.endless:
        first += middle + replace + changes[0] + [("Stop", "Harvesting before wave 20, it then falls by 20% per wave")] * harvest
        first.append(("Buy", "the items that grow with each wave, as early as possible"))
        sixth = [("Buy", "one more weapon in the last slot")] * ("free_slot_xp" in profile)
        second = add_stats[1] + changes[1] + sixth + [("Buy", "key items first, prices rise faster than materials"), ("Prepare", "two bosses on wave 30")] + tip
        third = add_stats[2] + changes[2] + [("Avoid", "contact, the pause between two hits gets shorter from wave 30"),
                                ("Prepare", "faster growth of the enemies from wave 36, two bosses on wave 40")]
        return first, second, third
    third = add_stats[2] + replace + changes[2] + [("Stop", "Harvesting")] * harvest + [("Prepare", "two bosses on wave 20")]
    return first + changes[0], add_stats[1] + middle + changes[1] + tip, third


def worth_showing(builds):
    """The builds, without the third one when it is too weak. The second one always stays."""
    return [b for i, b in enumerate(builds) if i < 2 or strength(b, builds[0]) >= WEAK_THIRD]


def phase_strength(build, builds):
    """Strength at the measured waves, in percent of the strongest of these builds at the same wave."""
    scores = [[run["score"] for run in b["runs"][-mode.measured:]] for b in builds]
    return [round(100 * math.exp(run["score"] - max(at))) for run, at in zip(build["runs"][-mode.measured:], zip(*scores))]


def stat_table(build, profile):
    """Where the stats of the last measured wave come from: character, weapons, upgrades.

    The first column also holds the levels, the waves and the stats converted by the character.
    """
    run = build["runs"][-1]
    weapons = add(class_stats(run["loadout"], profile), weapon_count_stats(run["loadout"], profile),
                  *({k: v * n for k, v in weapon.get("gives", {}).items()} for weapon, n in run["loadout"]))
    upgrades = add({s: n * UPGRADES[s] for s, n in run["bought"].items()}, *run["special"].values())
    rows = []
    for stat in UPGRADES:
        parts = [round(source.get(stat, 0) * gain(profile, stat)) for source in (weapons, upgrades)]
        total = round(run["raw"].get(stat, 0) * gain(profile, stat) if stat == "Dodge" else run["stats"].get(stat, 0))
        if total or any(parts):
            most = cap(profile, stat)
            rows.append({"stat": stat, "character": total - sum(parts), "weapons": parts[0], "upgrades": parts[1],
                         "total": total if most is None else min(most, total), "percent": stat in PERCENT})
    return rows


def shop_targets(page, character, spawns):
    """What to buy: [{name, reason, key}]. The key items first, then the others by their gain for their price,
    then the items that only make the materials easier to collect, and last those whose benefit is not measured.

    spawns tells whether the weapons place structures. An item is there when the lists of the build hold it, or when a rule of item_rules.py gives a reason to buy it.
    """
    items, entry, measured = page["items"], ENTRIES[character], {m.name: m for m in page["items"]["measured"]}
    keys = [*items["core"], *(items["good"] if mode.endless else ())][:SHOP_KEYS]
    bought = [n for part in ("core", "good", "favored", "tagged", "more", "economy") for n in items.get(part, ())]
    if page.get("tardigrade") == "buy":
        bought.append("Tardigrade")
    worth = lambda n: measured[n].gain / measured[n].price if n in measured else math.inf
    raised = [*page["upgrades"], *(["Structure"] if "Engineering" in page["upgrades"] or spawns else [])]
    listed = {}
    for name in dict.fromkeys([*bought, *measured]):
        why = item_rules.reason(ITEMS[name], entry, measured[name], raised, mode.endless) if name in measured else None
        if name in keys:
            why = "Key item: among those that add the most to the fight"
        elif name == "Tardigrade" and mode.endless:
            why = "Blocks one hit per wave"
        elif name in bought:
            why = why or (item_rules.EARLY if name in items.get("economy", ()) else "Also adds to the fight")
        if why and name not in page["avoidItems"]:
            listed[name] = why
    # A loss of health every second breaks one protection of Tardigrade: the reader chooses one or the other.
    harmful = [n for n in listed if any("You take" in e for e in ITEMS[n]["effects"])]
    if "Tardigrade" in listed and harmful:
        listed["Tardigrade"] += f". Not with {join(harmful)}"
        for name in harmful:
            listed[name] += ". Not with Tardigrade"
    last = {item_rules.GATHERED: 1, item_rules.NOT_MEASURED: 2}
    order = sorted(listed, key=lambda n: (keys.index(n) if n in keys else len(keys), last.get(listed[n], 0), -worth(n)))
    return [{"name": name, "reason": listed[name], **({"key": True} if name in keys else {})} for name in order]


def describe(build, character, builds):
    entry, profile = ENTRIES[character], CHARACTERS[character]
    early, middle, late = build["runs"][-mode.measured:]
    loadout, weapons = late["loadout"], build["copies"]
    order = sorted(late["bought"], key=lambda s: (-late["bought"][s], -early["bought"].get(s, 0)))
    offense = [s for s in order if s not in DEFENSE and s != "Range"]
    defense = [s for s in order if s in DEFENSE]
    # Everything bought until the first measured wave belongs to the first phase.
    phase = [sorted(more, key=lambda s: -more[s]) for more in (early["bought"], middle["added"], late["added"])]
    items, avoid = pick_items(build, character) if mode.endless else simulated_items(build, character)
    later = late_weapon(build, character)

    single, crowd, _ = damage(loadout, late["stats"], profile)
    sources = [s for w, _ in loadout for s in (w, w.get("burn"), w.get("spawn"), w.get("onHit")) if s] + profile.get("spawns", [])
    sources += [s["burn"] for s in sources if "burn" in s and "classes" not in s]
    used = {stat for s in sources for stat in s["scaling"]} | {rule[2] for rule in profile.get("per", ())} | set(order)
    if {"Scared Sausage"} & set(profile.get("items", ())) or "explosion_burn" in profile:
        used.add("Elemental Damage")
    if profile.get("builder_turret") or "Turret" in profile.get("items", ()) or profile.get("half_wave"):
        used.add("Engineering")
    unused = [s for s in ("Melee Damage", "Ranged Damage", "Elemental Damage", "Engineering") if s not in used]
    unused += [s for s in UPGRADES if (s in profile.get("useless", ()) or gain(profile, s) == 0 or s in entry["banned"]["upgrades"]) and s not in unused]
    peaceful = profile.get("health") == "peaceful"
    if peaceful:
        unused += [s for s in ("Damage", "Attack Speed", "Crit Chance") if s not in unused + order]
    targets = {}
    for stat in order:
        if stat == "Range":  # the reach of the weapon, among the figures, says more
            continue
        value, most = round(late["stats"][stat]), cap(profile, stat)
        reached = most is not None and value >= most
        targets[stat] = f"{most if reached else value}{'%' if stat in PERCENT else ''}{' (cap)' if reached else ''}"
    first, second, third = steps(build, character, later, phase)

    held, tier = sum(n for _, n in loadout), max((w["tier"] for w, _ in loadout), default=0)
    subject = (f"{COUNTS[held]} tier {'I' * tier if tier < 4 else 'IV'} weapon{'s reach' if held > 1 else ' reaches'}" if held
               else "The character reaches")
    figures = [] if peaceful else [f"{subject} about {round(single, -1):,.0f} damage per second on one enemy "
                                   f"and {round(crowd, -1):,.0f} on a group of {CROWD}."]
    if loadout:
        figures.append(f"Weapon reach at wave {mode.points[-1]['wave']}: {min(reach(w, own_stats(w, late['stats'], profile)) for w, _ in loadout):.0f}.")
    if harvesting := sum(w.get("gives", {}).get("Harvesting", 0) * n for w, n in loadout):
        figures.append(f"The weapons give +{harvesting:.0f} Harvesting, which the damage figures leave out.")
    if "Life Steal" in order:
        figures.append("Life Steal heals 10 HP per second at most.")
    if build.get("shares"):
        figures.append("This build shares a weapon with another one, because the other choices are clearly weaker.")
    if "limit" in profile:
        figures.append(profile["limit"])
    figures += [WEAPON_LIMITS[w["name"]] for w, _ in weapons if w["name"] in WEAPON_LIMITS]

    names = [plural(w["name"]) if n > 1 else w["name"] for w, n in weapons]
    means = join(offense[:3]) if offense else ""
    what = (join(names) if len(names) in (1, 2) else "Six different weapons" if names else "No weapon")
    counts = class_counts(weapons and [({"classes": w["classes"]}, n) for w, n in weapons], profile)
    start = entry["startingWeapons"][0] if profile.get("loadout") == "shop" else weapons[0][0]["name"] if weapons else ""
    page = {"name": build_name(build, profile), "mode": mode.name, "strength": strength(build, builds[0]),
            "requires": sorted({w["set"] for w in [*(w for w, _ in weapons), *late_of(build)]} - {"base", entry["set"]}),
            "summary": f"{what}{(' with ' if names else ': ') + means if means else ''}{', protected by ' + join(defense[:2]) if defense else ''}.",
            "start": start,
            "weapons": [{"name": w["name"], "count": n} for w, n in weapons],
            "classes": [{"name": c, "count": n, "bonus": CLASSES[c][str(n)]} for c, n in counts.items() if c in CLASSES],
            "lateWeapons": later, **({"change": [{"wave": wave, "count": n} for wave, n in weapons.held.items()]} if late_of(build) else {}),
            **({"hold": {"count": profile["weapons"][0], "wave": LAST_NORMAL, "xp": share}} if (share := profile.get("free_slot_xp")) else {}),
            "upgrades": order, "targets": targets, "items": items,
            "avoidStats": unused, "avoidItems": avoid, **({"tardigrade": advice} if (advice := tardigrade_advice(build, character)) else {}),
            "phases": [{"waves": waves, "goal": goal, "at": point["wave"], "strength": percent, "steps": [f"{action}: {what}" for action, what in todo]}
                       for point, percent, (waves, goal, todo) in zip(mode.points[-mode.measured:], phase_strength(build, builds), (
                           ("1 to 20", "Preparation", first), ("21 to 30", "Growth", second), ("31 to 40", "Survival", third))
                           if mode.endless else (
                           ("1 to 5", "Weapons and economy" if weapons else "Economy", first),
                           ("6 to 14", "Growth and defense", second), ("15 to 20", "Survival", third)))],
            "stats": stat_table(build, profile), "upgradeCount": sum(late["bought"].values()) + SPECIAL_COST * len(late["special"]),
            "why": figures}
    shop = shop_targets(page, character, any("spawn" in w for w, _ in loadout))
    for part in ("tagged", "more", "measured"):  # the shop grid already holds what the page needs from these lists
        del page["items"][part]
    return {**page, "shop": shop}


def compute(task):
    """Builds of one character in one mode."""
    character, name = task
    use(name)
    profile, own_set = CHARACTERS[character], ENTRIES[character]["set"]
    if profile.get("weapons") == 0:
        chosen = sorted(without_weapons(character), key=lambda b: -b["score"])
        own = chosen
    elif profile.get("loadout") == "shop":
        chosen = own = sorted(shop_weapons(character), key=lambda b: -b["score"])
        bought = [b["runs"][-1]["bought"] for b in worth_showing(chosen)]
        for build in chosen:  # the upgrades that stay useful whatever the shop sells
            build["shared"] = [s for s in sorted(bought[0], key=lambda s: -bought[0][s]) if all(s in b for b in bought)][:4]
    elif profile.get("loadout") == "different":
        chosen, own = (sorted(different_weapons(character, only), key=lambda b: -b["score"]) for only in (False, True))
    else:
        builds = halves(character) if profile.get("loadout") == "halves" else same_weapons(character)
        # The choice is made again for a reader who leaves an expansion out.
        chosen = choose(builds, profile.get("companion"))
        own = choose([b for b in builds if {w["set"] for w in [*(w for w, _ in b["copies"]), *late_of(b)]} <= {"base", own_set}], profile.get("companion"))
    chosen, own = worth_showing(chosen), worth_showing(own)
    note = " ".join(profile[part] for part in ("rule", "tip") if part in profile)
    result = {"character": character, "note": note, "builds": [describe(b, character, chosen) for b in chosen]}
    if [(b["copies"], late_of(b)) for b in own] != [(b["copies"], late_of(b)) for b in chosen]:
        result["withoutExpansions"] = [describe(b, character, own) for b in own]
    return result


def main():
    names = sys.argv[1:] or list(CHARACTERS)
    with Pool() as pool:
        results = pool.map(compute, [(name, chosen) for chosen in MODES for name in names], chunksize=1)
    for i, chosen in enumerate(MODES.values()):
        done, path = {}, DATA_FOLDER / chosen.file
        if sys.argv[1:]:
            done = {c["character"]: c for c in json.loads(path.read_text(encoding="utf-8"))["characters"]}
        for result in results[i * len(names):(i + 1) * len(names)]:
            done[result["character"]] = result
            print(chosen.name, result["character"], [(b["name"], b["strength"]) for b in result["builds"]])
        content = {"meta": {"gameVersion": DATA["statistics"]["gameVersion"], "generated": date.today().isoformat(),
                            "waves": [point["wave"] for point in chosen.points[-chosen.measured:]],
                            "expansions": sorted({c["set"] for c in DATA["characters"]} - {"base"}),
                            "tierWaves": [1, *(first for first, _, _ in economy.CHANCES)],
                            "thresholds": {"thirdBuild": WEAK_THIRD, "strong": STRONG, "average": AVERAGE}},
                   "notice": "Worked out from the game statistics. Not tested in the game.",
                   "strength": "Strength multiplies the estimated damage by the estimated survival.",
                   "characters": [done[c["name"]] for c in DATA["characters"] if c["name"] in done]}
        text = json.dumps(content, ensure_ascii=False, indent=1)
        text = re.sub(r'\{\s*("name": "[^"]*"),\s*("reason": "[^"]*")(?:,\s*("key": true))?\s*\}', lambda m: "{" + ", ".join(filter(None, m.groups())) + "}", text)
        path.write_text(text + "\n", encoding="utf-8")  # one line for each item of the shop targets


if __name__ == "__main__":
    main()
