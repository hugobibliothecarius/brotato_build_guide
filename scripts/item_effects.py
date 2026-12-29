"""What each item gives in the simulation, beyond the stats that its text adds. Read from the texts of the game, one by one.

An item that is absent from this list only adds stats, a structure or a pet: item_stats of generate_builds.py reads it.
EXACT, also for the items absent from this list: every effect is counted. AT_LEAST: a benefit is left out. AT_MOST: a drawback or a limit is left out.
UNKNOWN: the main effect has no measure, so the item is never a key item. item_rules.py can still show it.
"""
import math

import calibration as tune
import economy

EXACT, AT_LEAST, AT_MOST, UNKNOWN = "exact", "at least", "at most", "unknown"


def event(damage, per_second, area=False, **scaling):
    """Damage set off by an event, such as a kill or a pickup."""
    return {"damage": damage, "scaling": {stat.replace("_", " "): share for stat, share in scaling.items()},
            "perSecond": per_second, "critFactor": 1, **({"area": True} if area else {})}


def heal(per_second):
    return {"Self Damage": -per_second}


def read(model, now):
    """Effects of the items for one build at one wave: {name: {kind, stats, placed, log, gold, materials, xp, ...}}.

    now holds the loadout, the stats, the profile, the structures, the trees, the Luck, the shop and the wave measured.
    gold brings materials, xp brings experience, and materials brings both, for each later wave.
    log multiplies the damage: it is the logarithm of the factor.
    """
    wave, shop, seconds, effects = now.wave, now.shop, model.seconds_of(now.wave), {}

    def put(name, kind, stats=None, placed=(), **more):
        effects[name] = {"kind": kind, "stats": stats or {}, "placed": list(placed), **more}

    killed, picked = economy.kills(wave) / seconds, economy.materials(wave) / seconds
    eaten = economy.consumables(wave, now.trees, now.luck) / seconds
    crates = lambda w: economy.crates(w, now.trees, now.luck)
    crate_value = economy.crate_value
    one, crowd, parts = model.damage(now.loadout, now.stats, now.profile, now.placed)
    one, crowd = max(1, one), max(1, crowd)
    hits = sum(p.hits for p in parts)
    crit = sum(p.chance * p.hits for p in parts) / hits if hits else 0
    burns = [p.burn for p in parts]
    if "Scared Sausage" in now.profile.get("items", ()) or now.stats.get("Scared Sausage"):
        burns.append((1 + max(0, now.stats.get("Elemental Damage", 0))) * (1 + now.stats.get("Damage", 0) / 100))
    burn = max(burns, default=0)
    all_burns = sum(p.burn * n for p, (_, n) in zip(parts, now.loadout)) or burn
    burning = lambda more, group: 0.5 * math.log(max(1, one + more) / one) + 0.5 * math.log(max(1, crowd + group) / crowd)
    foes = [model.enemy(name, wave)[0] for name in model.ENEMIES]
    greek = min(math.log(h / one / (10 * math.log(1 + 0.1 * h / one))) for h in foes) if burn else 0
    elemental = burn > 0 or any("Elemental Damage" in w["scaling"] for w, _ in now.loadout)
    ice = min(math.log(1 + 0.1 * min(1, 3 * one / h)) for h in foes) if elemental else 0

    put("Barricade", AT_LEAST)
    put("Chameleon", AT_LEAST)
    put("Coral", AT_LEAST)
    put("Statue", AT_LEAST)
    put("Crystal", AT_LEAST)
    put("Triangle of Power", AT_MOST)
    put("Cauldron", EXACT, {"Damage": 20 * eaten * 2})
    put("Saltwater", AT_LEAST)
    put("Penguin", AT_LEAST)
    put("Regeneration Potion", AT_LEAST)
    put("Community Support", AT_MOST)
    put("Mud Lover", UNKNOWN)
    put("Sad Tomato", AT_MOST, {"HP Regeneration": 0})
    put("Eyepatch", AT_MOST)
    put("Seashell", AT_LEAST)
    put("Silver Bullet", EXACT, log=0.5 * math.log(1.25))
    put("Small Fish", EXACT, log=-math.log(0.25 / 1.1 + 0.75))
    up = 1 - 0.9 ** (hits * 5)
    put("Smelly Rafflesia", EXACT, log=0.5 * math.log(1 + 0.25 * up) + 0.5 * math.log(1 + 0.25 * (1 - 0.9 ** (hits * 5 / 3))))
    put("Ice Cube", EXACT, log=ice)
    put("Explosive Shells", AT_LEAST)
    put("Plastic Explosive", UNKNOWN)
    put("Honey", AT_LEAST)
    put("Eyes Surgery", EXACT, log=burning(0.25 * burn, 0.75 * burn))
    put("Snake", AT_LEAST, log=burning(0, burn))
    put("Frozen Heart", EXACT, log=burning(-0.5 * burn, -1.5 * burn))
    put("Greek Fire", EXACT, log=greek)
    put("Pyromaniac", EXACT, log=burning(all_burns - burn, 3 * (all_burns - burn)))
    put("Will-o'-Wisp", AT_MOST, {"Elemental Damage": 4 * max(0, wave - shop - 1) if burn else 0})
    put("Lantern", AT_LEAST)
    put("Bleeding Turret", AT_LEAST)
    put("Pocket Factory", EXACT, placed=[{**model.ITEMS["Turret"]["spawn"], "perSecond": model.ITEMS["Turret"]["spawn"]["perSecond"] * economy.trees_destroyed(wave, now.trees) / 2}])
    for name, kind in (("Blazemander", EXACT), ("Bonk Dog", AT_LEAST), ("Catling Gun", AT_LEAST), ("Mosquitor", AT_LEAST), ("Ratzilla", EXACT)):
        put(name, kind)
    put("Hungry Hungry Dinosaur", AT_LEAST)
    put("Dino Egg", UNKNOWN)
    put("Rusty Antenna", AT_LEAST)
    put("Wandering Bot", UNKNOWN)
    put("Scapegoat", UNKNOWN)
    put("Jellyshield", UNKNOWN)
    put("Doc Moth", UNKNOWN)
    put("Baby Elephant", EXACT, placed=[event(1, 0.25 * picked, Luck=0.25)])
    put("Cyberball", EXACT, placed=[event(1, 0.25 * killed, Luck=0.25)])
    put("Baby with a Beard", EXACT, placed=[event(1, killed, Ranged_Damage=1)])
    put("Rip and Tear", EXACT, placed=[event(10, 0.2 * killed, True, Melee_Damage=0.5)])
    put("Spicy Sauce", EXACT, placed=[event(10, 0.5 * eaten, True, Max_HP=1)])
    put("Sunken Bell", AT_MOST, placed=[event(100, 1 / seconds, True, Melee_Damage=5, Ranged_Damage=5, Elemental_Damage=5, Engineering=5)])
    put("Riposte", AT_LEAST)
    put("Kraken's Eye", AT_LEAST, {"Curse": 15})
    put("Infected Skin", AT_LEAST)
    put("Magma Boots", AT_LEAST, {"Self Damage": 0})
    put("Exothermic Reaction", UNKNOWN)
    put("Fruit Basket", AT_MOST)
    put("Extra Stomach", AT_MOST, {"Max HP": sum((min(8, economy.consumables(w, now.trees, now.luck)) for w in range(shop + 1, wave)))})
    put("Cute Monkey", EXACT, heal(0.08 * picked))
    put("Goblet", EXACT, heal(0.15 * killed))
    put("Tentacle", EXACT, heal(0.2 * killed * (crit + 0.03)))
    put("Eldritch Figurine", UNKNOWN)
    put("Medical Turret", AT_MOST, heal(3 / 2.2))
    put("Adrenaline", AT_MOST)
    put("Fried Rice", EXACT, {"HP Regeneration": 3 if burn else 0})
    put("Esty's Couch", AT_MOST)
    put("Fairy", UNKNOWN)
    put("Bag", EXACT, gold=lambda w: 15 * crates(w))
    put("Lumberjack Shirt", AT_LEAST)
    put("Dig Site", EXACT, gold=lambda w: crate_value(w) / 3)
    put("Treasure Map", EXACT, gold=lambda w: 0.2 * crates(w) * crate_value(w))
    put("Whistle", AT_LEAST, gold=lambda w: 0.5 * economy.loot_aliens(w) * (8 + crate_value(w)))
    put("Lure", EXACT, gold=lambda w: 2 * (8 + crate_value(w)) if w == shop + 1 else 0)
    put("Metal Detector", EXACT, materials=lambda w: 0.05 * economy.materials(w))
    put("Lootworm", AT_MOST, materials=lambda w: 0.1 * economy.materials(w))
    put("Starfish", EXACT, materials=lambda w: 0.2 * economy.materials(w))
    put("Gobbler's Hat", EXACT, gold=lambda w: 0.7 * (economy.materials(w) + 3 * economy.trees_destroyed(w, 0)))
    put("Hunting Trophy", EXACT, gold=lambda w: 0.33 * crit * economy.kills(w))
    put("Black Flag", EXACT, {"Curse": 5, "Foes": 10}, gold=lambda w: 0.5 * 5 / 55 * economy.kills(w))
    put("Flare", AT_LEAST, {"Foes": 10})
    put("Crown", EXACT, crown=True)
    put("Piggy Bank", UNKNOWN)
    put("Coupon", EXACT, gold=lambda w: 0.05 * economy.materials(w))
    put("Dangerous Bunny", EXACT, gold=lambda w: economy.reroll_price(w, tune.REROLLS))  # the free reroll comes first and raises no price
    put("Spyglass", EXACT, gold=lambda w: 0.25 * sum(economy.reroll_price(w, i + 1) for i in range(tune.REROLLS)))
    put("Recycling Machine", EXACT, gold=lambda w: crates(w) * 0.35 * model.price(w, 37))
    put("Titanium Excess", UNKNOWN)
    put("Goldfish", UNKNOWN)
    put("Mirror", UNKNOWN)
    put("Peacock", AT_MOST, xp=lambda w: economy.materials(w) * (1 if w == shop + 1 else 0))
    put("Celery Tea", AT_MOST, xp=lambda w: economy.materials(w) * (0.05 * (w - shop - 1) + (0.5 if w == shop + 1 else 0)))
    put("Barnacle", AT_MOST, {"Curse": wave - shop}, better_upgrades=0.35)
    put("Hourglass", AT_MOST, gold=lambda w: economy.materials(shop) if w == shop + 1 else 0, xp=lambda w: economy.materials(shop) if w == shop + 1 else 0)
    put("Gentle Alien", EXACT, {"Foes": 5})
    put("Mouse", EXACT, {"Foes": 10})
    put("Candle", EXACT, {"Foes": -10})
    put("White Flag", EXACT, {"Foes": -5})
    put("Bait", AT_MOST)
    put("Snail", UNKNOWN)
    put("Ugly Tooth", UNKNOWN)
    put("Scarf", AT_MOST)
    put("Pocket Watch", UNKNOWN)
    put("Lifeform Scanner", UNKNOWN)
    put("Corrupted Shard", EXACT, {"Curse": 1})
    put("Fish Hook", AT_MOST, {"Curse": 1})
    put("Boosted Mitosis", UNKNOWN)
    put("Evolved Leap", UNKNOWN)
    put("Shaving Foam Can", UNKNOWN)
    put("Jamming Backpack", UNKNOWN)
    put("Virus", UNKNOWN)
    put("Chimera Cells", UNKNOWN)
    put("Wildfire Mutation", UNKNOWN)
    put("Anvil", UNKNOWN)
    put("Axolotl", UNKNOWN)
    put("Bone Dice", EXACT, {"Damage": 0.5 * tune.REROLLS * max(0, wave - shop), "Max HP": -0.1 * tune.REROLLS * max(0, wave - shop)})
    put("Candy Bag", AT_MOST, {x: 0.5 * max(0, wave - shop) for x in model.UPGRADES})
    put("Failsafe Core", UNKNOWN)
    put("Padding", AT_LEAST)
    put("Handcuffs", AT_MOST, {"Max HP": -max(0, wave - shop)})
    put("Shackles", AT_MOST)
    put("Knot", AT_MOST)
    put("Weird Ghost", AT_MOST)
    put("Plastic Boots", UNKNOWN)
    put("Snowball", AT_LEAST, {"Elemental Damage": 1})
    put("Fossil: Tooth", UNKNOWN)
    fossils = {"Jaw": {"Life Steal": 1}, "Left Arm": {"Armor": 1}, "Left Leg": {"Speed": 3}, "Right Arm": {"Max HP": 2}, "Right Leg": {"Range": 10}, "Skull": {"Damage": 4}, "Spine": {"HP Regeneration": 2}, "Tail": {"Harvesting": 3}}
    for name, given in fossils.items():
        put("Fossil: " + name, AT_LEAST, given)
    return effects
