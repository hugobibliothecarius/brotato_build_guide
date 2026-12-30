"""Simulated runs on Danger 5, from wave 1 to wave 20: levels, then the shop, with a new state after each purchase.

An item is judged with the stats that the character has when the shop offers it. The gain unit is one tier II upgrade.
Usage, to compare calibrations: python3 scripts/simulate.py Engineer Mage
"""
import copy
import math
import random
import re
import sys
from collections import defaultdict
from types import SimpleNamespace

import calibration as tune
import economy
import generate_builds as model
import item_effects

LAST = 20
ECONOMY_TAGS = {"Harvesting", "Economy", "XP Gain", "Luck", "Pickup", "Exploration", "Consumable"}
KEPT_MATERIALS = re.compile(r"aterials you have|your materials at the start of waves")
ENEMY_CHANGES = ("Enemy Health", "Enemy Damage")


def weapon_tier(wave):
    return 1 if wave <= 5 else 2 if wave <= 9 else 3 if wave <= 17 else 4


def target(shop):
    """The next hard wave, and its weight. Wave 20 has the rest."""
    return next(((wave, weight) for wave, weight in tune.TARGET_WAVE_WEIGHTS.items() if shop < wave), (LAST, 0))


class State:
    """What the character owns at one moment of the run."""

    def __init__(self, copies, character):
        self.character, self.copies = character, copies
        self.entry, self.profile = model.ENTRIES[character], dict(model.CHARACTERS[character])
        self.raw = {}                            # stats bought
        self.per_wave, self.per_level = {}, {}   # stats that grow
        self.rules, self.placed = [], []         # stats that follow another one, structures
        self.damage_log = self.survival_log = 0  # factors on damage and on survival, as logarithms
        self.flows = []                          # items that bring materials or experience
        self.belt = self.crown = False
        self.better_upgrades = 0
        self.owned, self.history = defaultdict(int), []
        self.loadouts = {}
        texts = self.entry["effects"]
        self.dropped = 1 + sum(int(m[1]) for e in texts if (m := re.match(r"([+-]\d+)% materials dropped", e))) / 100
        self.growth = 1.05 + sum(int(m[1]) for e in texts if (m := re.search(r"Harvesting increases by an additional (\d+)%", e))) / 100
        self.spends_all = any(e.startswith("-100% of your materials") for e in texts)

    def copy(self):
        new = copy.copy(self)
        for name in ("profile", "raw", "per_wave", "per_level", "owned", "rules", "placed", "flows", "history"):
            setattr(new, name, copy.copy(getattr(self, name)))
        new.loadouts = {} if self.loadouts else self.loadouts
        return new

    def loadout(self, wave):
        key = weapon_tier(wave), self.raw.get("Weapon Slot", 0), sum(p["wave"] < wave for p in model.CHECKPOINTS)
        if key not in self.loadouts:
            point = model.CHECKPOINTS[min(key[2], len(model.CHECKPOINTS) - 1)]
            held = model.loadout_at(self.copies, self.profile, point)
            low, high = self.profile.get("tiers", (1, 4))
            tier = min(high, max(low, key[0]))
            self.loadouts[key] = [(model.read_weapon(model.WEAPONS[w["name"]], tier), n + key[1] * (i == 0)) for i, (w, n) in enumerate(held)]
        return self.loadouts[key]

    def luck(self):
        return (self.raw.get("Luck", 0) + self.profile.get("stats", {}).get("Luck", 0)) * model.gain(self.profile, "Luck")

    def trees(self):
        return self.raw.get("Trees", 0) + self.profile.get("trees", 0)

    def stats_at(self, wave, now):
        """Loadout and stats at a wave, with what grows between now and this wave."""
        loadout, later = self.loadout(wave), max(0, wave - now)
        raw = model.add(model.start_stats(self.profile, loadout, wave), self.raw,
                        *({s: v * later for s, v in grown.items()} for grown in (self.per_wave, self.per_level)))
        if (curse := raw.get("Curse", 0) * model.gain(self.profile, "Curse")) > 0:
            cursed = 0.5 * curse / (50 + curse)
            raw = model.add(raw, {"Enemy Health": 100 * cursed * (1.5 + 0.02 * curse), "Enemy Damage": 25 * cursed})
        if foes := raw.pop("Foes", 0):
            for stat in ENEMY_CHANGES:
                raw[stat] = ((1 + raw.get(stat, 0) / 100) * (1 + foes / 100) - 1) * 100
        if self.rules:
            seen = model.final(raw, self.profile)
            seen["Structure"] = sum("critFactor" not in p for p in self.placed) + sum(n for w, n in loadout if "spawn" in w)
            raw = model.add(raw, *({stat: amount * (len(loadout) if source is None else int(max(0, seen.get(source, 0)) / abs(every)))}
                                   for stat, amount, source, every in self.rules))
        raw.pop("Trees", None)
        raw["Fruits"] = economy.consumables(wave, self.trees(), self.luck()) / economy.seconds(wave)
        return loadout, raw

    def as_build(self, wave, now):
        """The state in the form of a build, for the items whose value depends on the enemies."""
        loadout, raw = self.stats_at(wave, now)
        return {"runs": [{"loadout": loadout, "raw": raw, "stats": model.final(raw, self.profile)}]}

    def force(self, wave, now):
        """Score at a wave."""
        loadout, raw = self.stats_at(wave, now)
        share, dealt = model.damage_weight(wave), self.damage_log
        if self.belt:
            build = {"runs": [{"loadout": loadout, "raw": raw, "stats": model.final(raw, self.profile)}]}
            dealt += min(model.belt_gain(build, self.profile, foe) for foe in model.ENEMIES)
        return model.score(loadout, raw, self.profile, self.placed) + 2 * (share * dealt + (1 - share) * self.survival_log)

    def goal(self, shop):
        """Score that the purchases of this shop raise: the next hard wave and wave 20."""
        wave, weight = target(shop)
        return (weight * self.force(wave, shop) if weight else 0) + (1 - weight) * self.force(LAST, shop)

    def income(self, wave, harvesting):
        """Materials to spend and experience of a wave."""
        luck, curse = self.luck(), max(0, self.raw.get("Curse", 0))
        both = (self.dropped * economy.materials(wave) * (1 + self.raw.get("Foes", 0) / 100) * (1 + 0.33 * 0.5 * curse / (50 + curse))
                + 3 * economy.trees_destroyed(wave, self.trees())
                + harvesting * (model.gain(self.profile, "Harvesting") if harvesting > 0 else 1))
        gold = both + economy.crates(wave, self.trees(), luck) * economy.crate_value(wave)
        for effect in self.flows:
            more = effect["materials"](wave) if "materials" in effect else 0
            gold += more + (effect["gold"](wave) if "gold" in effect else 0)
            both += more + (effect["xp"](wave) if "xp" in effect else 0)
        faster = 1 + (self.raw.get("XP Gain", 0) + self.profile.get("xp_gain", 0)) / 100
        if share := self.profile.get("free_slot_xp"):
            faster += share / 100 * model.free_slots(self.profile, wave)
        return gold, both * faster * self.profile.get("xp", 1)

    def next_harvesting(self, harvesting):
        return harvesting * (self.growth + 0.08 * self.crown) if harvesting > 0 else harvesting

    def future(self, shop, harvesting, experience):
        """Upgrades that the materials and the experience of the next waves bring."""
        worth, luck, start = 0, self.luck(), economy.level_reached(experience)
        for wave in range(shop + 1, LAST + 1):
            gold, more = self.income(wave, harvesting)
            experience += more
            if wave < LAST:
                worth += gold / economy.price(wave, tune.UPGRADE_PRICE) / self.profile.get("price", 1)
            harvesting = self.next_harvesting(harvesting)
        levels, end = 0, economy.level_reached(experience)
        for level in range(int(start) + 1, int(end) + 1):
            levels += economy.upgrade_size(level, luck)
        levels += (end - max(start, int(end))) * economy.upgrade_size(int(end) + 1, luck)
        return worth + levels * (1 + self.better_upgrades) * self.profile.get("level_gain", 1)

    def best_upgrade(self, shop):
        """The upgrade that adds the most to the score: (gain, stat)."""
        now, never = self.goal(shop), {*self.entry["banned"]["upgrades"], *self.profile.get("useless", ()), "Luck", "Harvesting"}
        rated = []
        for stat, value in model.UPGRADES.items():
            if stat not in never and model.gain(self.profile, stat):
                self.raw[stat] = self.raw.get(stat, 0) + value
                rated.append((self.goal(shop) - now, stat))
                self.raw[stat] -= value
        return max(rated)


class Shop:
    """The items of one shop, read for the state of the character when the shop opens."""

    def __init__(self, state, wave):
        self.wave, self.read, self.given = wave, {}, {}
        for measured in {target(wave)[0], LAST}:
            loadout, raw = state.stats_at(measured, wave)
            self.read[measured] = item_effects.read(model, SimpleNamespace(
                loadout=loadout, stats=model.final(raw, state.profile), profile=state.profile, placed=state.placed,
                trees=state.trees(), luck=state.luck(), shop=wave, wave=measured))

    def kind(self, name):
        return self.read[LAST].get(name, {}).get("kind", item_effects.EXACT)

    def add(self, state, name, measured=LAST):
        """The state with one more item."""
        item, new, effect = model.ITEMS[name], state.copy(), self.read[measured].get(name, {})
        if name not in self.given:
            self.given[name] = model.item_stats(item, state.profile, loose=True, grow=False)
        given = self.given[name]
        stats = model.add(given.stats, effect.get("stats", {}))
        if limit := stats.pop("Dodge Cap", 0):
            new.profile["caps"] = {**new.profile.get("caps", {}), "Dodge": limit}
        new.raw = model.add(new.raw, stats)
        placed = [*given.placed, *effect.get("placed", ())]
        new.placed += placed
        new.rules += given.rules
        grown = {"per_wave": {}, "per_level": {}}
        for text in item["effects"]:
            if (found := model.GROWTH.match(text)) and found[2] in model.UPGRADES:
                kind = "per_wave" if "wave" in found[3] else "per_level"
                grown[kind] = model.add(grown[kind], {found[2]: int(found[1])})
        for kind, more in grown.items():
            setattr(new, kind, model.add(getattr(new, kind), more))
        new.damage_log += effect.get("log", 0)
        if name == "Adrenaline":  # a dodge heals 2.5 HP on average
            seen = model.final(state.stats_at(measured, self.wave)[1], state.profile)
            hit = max(model.enemy(foe, measured)[1] for foe in model.ENEMIES) / (1 + max(0, seen.get("Armor", 0)) / 15)
            dodge = min(model.CAPS["Dodge"], max(0, seen.get("Dodge", 0)) + 5) / 100
            new.survival_log += math.log((1 - dodge) / max(0.01, 1 - dodge - dodge * 2.5 / hit))
        elif name == "Tardigrade":
            build = state.as_build(measured, self.wave)
            new.survival_log += min(model.tardigrade_gain(build, state.profile, foe) for foe in model.ENEMIES)
        new.belt = new.belt or name == "Giant Belt"
        new.crown = new.crown or effect.get("crown", False)
        new.better_upgrades += effect.get("better_upgrades", 0)
        if effect.keys() & {"gold", "materials", "xp"}:
            new.flows.append(effect)
        new.owned[name] += 1
        new.history.append(SimpleNamespace(
            name=name, wave=self.wave, stats=stats, placed=placed, rules=given.rules, limit=limit, belt=name == "Giant Belt", **grown,
            damage_log=new.damage_log - state.damage_log, survival_log=new.survival_log - state.survival_log))
        return new

    def gain(self, state, name, before, unit, harvesting, experience, future):
        """What the item adds: (combat, economy, new state), in tier II upgrades."""
        new = self.add(state, name)
        wave, weight = target(self.wave)
        after = (1 - weight) * new.force(LAST, self.wave)
        if weight:
            after += weight * self.add(state, name, wave).force(wave, self.wave)
        more = new.raw.get("Harvesting", 0) - state.raw.get("Harvesting", 0)
        return (after - before) / unit, new.future(self.wave, harvesting + more, experience) - future, new


def without(state, bought, levels):
    """The final state without one item and what it made grow."""
    new = state.copy()
    minus = lambda stats, times: {stat: -value * times for stat, value in stats.items()}
    new.raw = model.add(new.raw, minus(bought.stats, 1), minus(bought.per_wave, LAST - bought.wave), minus(bought.per_level, levels - bought.level))
    for name in ("placed", "rules"):
        kept = getattr(new, name)
        for part in getattr(bought, name):
            kept.remove(part)
    new.damage_log -= bought.damage_log
    new.survival_log -= bought.survival_log
    new.belt = new.belt and not bought.belt
    if bought.limit:
        new.profile["caps"] = model.CHARACTERS[state.character].get("caps", {})
    return new


def offered_items(character, copies, visiting=False):
    """Items that the shop can offer to this character, and that the method can judge.

    The runs buy the items of the base game and of the expansion of the character. visiting gives those of the other expansions instead:
    they are only compared, so that the builds and the key items stay the same for a reader without these expansions.
    """
    entry, profile = model.ENTRIES[character], model.CHARACTERS[character]
    banned, out = entry["banned"], []
    owned = {n for e in entry["effects"] for n in re.findall(r"^You start with \d+ (.+)$", e)} | {*profile.get("items", ())}
    for item in model.DATA["items"]:
        if ((item["set"] in ("base", entry["set"])) == visiting or model.number(item["price"]) <= 1 or item["name"] in banned["items"]
                or set(item["tags"]) & set(banned["groups"]) or profile.get("builder_turret") and model.places_structure(item)
                or item["name"] in owned and str(item["limit"]) == "1"
                or profile.get("health") and any(e.startswith("You take") for e in item["effects"])):
            continue
        out.append(item)
    return out


def play(copies, character, seed, compared=None):
    """One run: what each item bought adds to the final score, and the gain of each item seen.

    compared receives the gain of every item of a tier in one shop, whether or not the shop offers it: {name: [times, combat, economy]}.
    """
    rng, state, items = random.Random(seed), State(copies, character), offered_items(character, copies)
    harvesting = state.profile.get("stats", {}).get("Harvesting", 0)
    purse = experience = levels = 0
    unit, seen = 1e-3, defaultdict(lambda: [0, 0.0, 0.0])
    for wave in range(1, LAST + 1):
        gold, more = state.income(wave, harvesting)
        state.raw = model.add(state.raw, state.per_wave)
        purse = (0 if state.spends_all else purse) + gold * tune.ITEM_BUDGET
        experience += more
        harvesting = state.next_harvesting(harvesting)
        while levels < int(economy.level_reached(experience)):
            levels += 1
            state.raw = model.add(state.raw, state.per_level)
            size = economy.upgrade_size(levels, state.luck()) * (1 + state.better_upgrades) * state.profile.get("level_gain", 1)
            if not size:
                continue
            _, stat = state.best_upgrade(min(wave, LAST - 1))
            if wave < LAST:  # these two stats are worth more than one upgrade early in the run
                future = state.future(wave, harvesting, experience)
                for choice in {"Luck", "Harvesting"} - set(state.entry["banned"]["upgrades"]):
                    state.raw[choice] = state.raw.get(choice, 0) + model.UPGRADES[choice]
                    more = model.UPGRADES[choice] if choice == "Harvesting" else 0
                    worth = state.future(wave, harvesting + more, experience) - future
                    state.raw[choice] -= model.UPGRADES[choice]
                    if worth > 1:
                        stat = choice
            state.raw[stat] = state.raw.get(stat, 0) + model.UPGRADES[stat] * size
            harvesting += model.UPGRADES[stat] * size * (stat == "Harvesting")
        if wave == LAST:
            break
        unit, shop = max(1e-3, state.best_upgrade(wave)[0]), Shop(state, wave)
        available = lambda i: state.owned[i["name"]] < min(int(i["limit"] or 9), tune.MOST_COPIES[int(i["tier"])])
        cost = lambda i: economy.price(wave, model.number(i["price"]))
        if compared is not None and wave in tune.TIER_WAVES.values():
            before, future = state.goal(wave), state.future(wave, harvesting, experience)
            for item in items + offered_items(character, copies, visiting=True):
                if tune.TIER_WAVES[int(item["tier"])] == wave and available(item):
                    combat, later, _ = shop.gain(state, item["name"], before, unit, harvesting, experience, future)
                    compared[item["name"]] = [a + b for a, b in zip(compared[item["name"]], (1, combat, later))]
        for _ in range(tune.REROLLS + 1):  # the first offer, then the rerolls, paid outside of the purse of the items
            offer = []
            for _ in range(4):
                if rng.random() <= tune.ITEM_SLOT_CHANCE:
                    tier = rng.choices((1, 2, 3, 4), economy.tiers(wave, state.luck()))[0]
                    if left := [i for i in items if int(i["tier"]) == tier and available(i) and i not in offer]:
                        offer.append(rng.choice(left))
            first = True
            while offer:
                before, future, best = state.goal(wave), state.future(wave, harvesting, experience), None
                for item in offer:
                    combat, later, new = shop.gain(state, item["name"], before, unit, harvesting, experience, future)
                    ratio = (combat + later) * economy.price(wave, tune.UPGRADE_PRICE) / cost(item)
                    if first:
                        count = seen[item["name"]]
                        count[0], count[1], count[2] = count[0] + 1, count[1] + combat, count[2] + later
                    if (ratio > 1 and shop.kind(item["name"]) != item_effects.UNKNOWN
                            and cost(item) * state.profile.get("price", 1) <= purse and (best is None or ratio > best[0])):
                        best = ratio, item, new, later
                first = False
                if best is None:
                    break
                _, item, new, later = best
                harvesting += new.raw.get("Harvesting", 0) - state.raw.get("Harvesting", 0)
                purse -= cost(item) * state.profile.get("price", 1)
                state = new
                state.history[-1].level, state.history[-1].economy = levels, later
                offer.remove(item)
                unit = max(1e-3, state.best_upgrade(wave)[0])
    final, added = state.force(LAST, LAST), defaultdict(lambda: [0.0, 0.0])
    for bought in state.history:
        added[bought.name][0] += (final - without(state, bought, levels).force(LAST, LAST)) / unit
        added[bought.name][1] += bought.economy
    return added, seen


def linked(character, name):
    """Does an economy item suit the character itself? They share a tag of the game, or both depend on the materials kept."""
    entry, item = model.ENTRIES[character], model.ITEMS[name]
    return bool(set(entry["tags"]) & set(item["tags"]) & ECONOMY_TAGS) or (
        any(re.search(r"for every \d+ Materials you have", e) for e in entry["effects"]) and any(KEPT_MATERIALS.search(e) for e in item["effects"]))


def judge(copies, character, runs=None):
    """Items of a build, from the simulated runs: key, good, favored, tagged, more, avoid, economy, useful and unmeasured.

    The key items are those that add the most to the fight. An economy item joins them only when it suits the character.
    """
    runs = runs or tune.RUNS
    added, seen, compared = defaultdict(lambda: [0.0, 0.0]), defaultdict(lambda: [0, 0.0, 0.0]), defaultdict(lambda: [0, 0.0, 0.0])
    for seed in range(runs):
        for total, one in zip((added, seen), play(copies, character, seed, compared if seed < tune.TIER_RUNS else None)):
            for name, values in one.items():
                total[name] = [a + b for a, b in zip(total[name], values)]
    kinds = {name: effect["kind"] for name, effect in Shop(State(copies, character), 1).read[LAST].items()}
    kind = lambda name: kinds.get(name, item_effects.EXACT)
    economic = {n for n, (fight, later) in added.items() if later > max(0, fight)}
    suited = {n for n in economic if linked(character, n)}
    worth = {n: (fight + later if n in suited else fight) / runs for n, (fight, later) in added.items() if n in suited or n not in economic}
    ranked = sorted((n for n in worth if worth[n] > 0), key=lambda n: -worth[n])
    sure = [n for n in ranked if kind(n) != item_effects.AT_MOST]  # a gain without its drawback cannot make a key item
    kept = [i["name"] for i in offered_items(character, copies)
                  if kind(i["name"]) == item_effects.UNKNOWN and set(i["tags"]) <= ECONOMY_TAGS and linked(character, i["name"])]
    core = sure[:tune.KEY_ITEMS - len(kept)] + kept
    good = [n for n in ranked if n not in core][:4]
    mean = {n: (fight + later) / times for n, (times, fight, later) in seen.items()}
    favored = [n for n in sorted(mean, key=lambda n: -mean[n] / model.number(model.ITEMS[n]["price"]))
               if mean[n] > 0 and kind(n) != item_effects.UNKNOWN and set(model.ENTRIES[character]["tags"]) & set(model.ITEMS[n]["tags"])]
    avoid = [n for n in sorted(mean, key=mean.get) if mean[n] < 0 and kind(n) in (item_effects.EXACT, item_effects.AT_MOST)][:3]
    favored = [n for n in favored if n not in core + good]
    # The next items that the shop favors, by the gain when the shop offers them: a rare item is seldom bought in the runs.
    tagged = sorted(favored[4:], key=lambda n: -mean[n])[:tune.MORE_ITEMS]
    more = [n for n in ranked if n not in core + good + favored[:4] + tagged][:tune.MORE_ITEMS]
    # What each item adds in one shop, and its price, both in tier II upgrades. item_rules.py decides from it what the page shows.
    def measure(name, times, fight, later):
        wave, price = tune.TIER_WAVES[int(model.ITEMS[name]["tier"])], model.number(model.ITEMS[name]["price"])
        return SimpleNamespace(name=name, gain=(fight + later) / times, price=economy.price(wave, price) / economy.price(wave, tune.UPGRADE_PRICE),
                               kind=kind(name), income=later > fight)

    measured = [measure(name, *values) for name, values in compared.items()]
    return SimpleNamespace(core=core, measured=measured, good=good, favored=favored[:4], tagged=tagged, more=more, avoid=avoid,
                           economy=sorted(economic - suited, key=lambda n: -sum(added[n]))[:6], worth=worth)


if __name__ == "__main__":
    for name in sys.argv[1:]:
        build = model.compute((name, "danger-5"))["builds"][0]
        found = judge([(model.WEAPONS[w["name"]], w["count"]) for w in build["weapons"]], name)
        print(name, build["name"], *(f"\n  {part}: {', '.join(getattr(found, part))}" for part in ("core", "good", "favored", "tagged", "more", "avoid", "economy")))
