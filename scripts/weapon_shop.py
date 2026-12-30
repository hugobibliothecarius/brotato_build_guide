"""How many copies of a late weapon a run can gather, from the odds of the shop.

A late weapon only exists at the higher tiers. The run starts with another weapon of the same class, fills its slots,
then buys the late weapon each time the shop offers it. The count is compared with the same run without the change:
the method supposes six weapons of tier III at wave 14 and of tier IV at wave 20, and both runs get the same luck.
Source: page "Shop" of the Brotato Wiki, sections "Item/Weapon Chance", "Weapons & Classes" and "Combining".
"""
import random
from functools import lru_cache

import calibration as tune
import economy

SAME_WEAPON, SAME_CLASS = 0.20, 0.15            # pools of the weapons offered. The rest comes from all the weapons
EARLY_CLASS = {1: 0.15, 2: 0.12, 3: 0.09, 4: 0.06, 5: 0.03}   # more weapons of the same class in the first shops


def income(wave):
    """Materials of a wave. After wave 20 the enemies stay as many and drop fewer materials."""
    import generate_builds as model
    return economy.materials(wave) if wave <= 20 else economy.materials(20) * model.material_chance(wave) / model.material_chance(20)


def inflation(wave):
    import generate_builds as model
    return 1 + model.endless_factor(wave) / 5


def offers(rng, wave):
    """Weapons shown in one view of the shop."""
    if wave <= 2:
        return 2
    sure = 1 if wave <= 5 else 0
    return sure + sum(rng.random() > tune.ITEM_SLOT_CHANCE for _ in range(4 - sure))


def play(rng, pool, first, late, slots, luck, cost, waves, low, high):
    """Copies gathered, in tier I weapons: {wave: (first, late)}. A tier II weapon is worth two of them, and so on."""
    units, held, money, out = {first: 2 ** (low - 1), late: 0}, 1, 0.0, {}
    classes = {first: set(pool[first]["classes"])}
    if late:
        classes[late] = set(pool[late]["classes"])
    by_tier = {t: [n for n, w in pool.items() if str(t) in w["tiers"]] for t in range(low, high + 1)}
    near_by = {(t, k): [n for n in by_tier[t] if set(pool[n]["classes"]) & set().union(*(classes[x] for x in k))]
               for t in by_tier for k in ((first,), (first, late)) if None not in k}
    for wave in range(1, max(waves)):
        odds, factor = economy.tiers(wave, luck), inflation(wave) * cost
        money += income(wave) * (1 - tune.ITEM_BUDGET)
        for view in range(1 + tune.REROLLS):
            if view:
                money -= min(money, economy.reroll_price(wave, view) * inflation(wave))
            for _ in range(offers(rng, wave)):
                draw, tier, total = rng.random(), 1, 0
                for n, chance in enumerate(odds, 1):
                    total += chance
                    if draw <= total:
                        tier = n
                        break
                tier = min(high, max(low, tier))
                owned = [n for n, u in units.items() if n and u]
                roll, near = rng.random(), SAME_CLASS + EARLY_CLASS.get(wave, 0)
                fits = by_tier[tier]
                chosen = [n for n in owned if n in fits] if roll < SAME_WEAPON else \
                    near_by[tier, tuple(owned)] if roll < SAME_WEAPON + near else fits
                name = rng.choice(chosen or fits)
                price = economy.price(wave, float(pool[name]["tiers"][str(tier)]["price"])) * factor if name in units else 0
                if name not in units or price > money or name == first and units[late] and held >= slots:
                    continue
                units[name] += 2 ** (tier - 1)
                held, money = held + 1, money - price
        if wave + 1 in waves:
            out[wave + 1] = units[first], units.get(late, 0)
    return out


def weapons_sold(first, sets, kind):
    import generate_builds as model
    return {**{w["name"]: w for w in model.DATA["weapons"] if w["set"] in sets and kind in (None, model.read_weapon(w, 4)["kind"])},
            first: model.WEAPONS[first]}


@lru_cache(maxsize=None)
def single(seed, first, slots, luck, cost, sets, kind, low, high, waves):
    return play(random.Random(seed), weapons_sold(first, sets, kind), first, None, slots, luck, cost, waves, low, high)


@lru_cache(maxsize=None)
def gathered(first, late, slots, luck, cost, sets, kind, low, high, waves=(14, 20, 30, 40)):
    """Average copies in tier I weapons at each wave: {wave: (first alone, first, late)}."""
    pool = weapons_sold(first, sets, kind)
    total = {w: [0, 0, 0] for w in waves}
    for seed in range(tune.WEAPON_RUNS):
        alone = single(seed, first, slots, luck, cost, sets, kind, low, high, waves)
        both = play(random.Random(seed), pool, first, late, slots, luck, cost, waves, low, high)
        for w in waves:
            for i, value in enumerate((alone[w][0], *both[w])):
                total[w][i] += value / tune.WEAPON_RUNS
    return total
