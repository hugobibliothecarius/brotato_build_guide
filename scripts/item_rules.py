"""Which items a page shows, and why. The same rules apply to every character: no item is chosen by hand for a character.

The rules read three things: the gain measured by the calculation, the tags of the game, and the texts of the game.
  NEEDS     what the text of an item must say to answer an effect of a character.
  USELESS   what the text of an item says when an effect of a character makes the item useless or harmful.
  HIDDEN    benefits that the calculation leaves out.
rules.md explains the rules.
"""
import re

import calibration as tune
from item_effects import AT_LEAST, AT_MOST, UNKNOWN

INCOME = r"^\+\d+%? (of your )?materials?\b|^Gain .*materials|gain 1 material|double (it|the value)"
PRICES = r"^-\d+% (Items|Reroll) Price|free reroll|^Gain .*materials from recycling items"
EXPERIENCE = r"^\+\d+% XP Gain"
SLOWER_ENEMIES = r"^-\d+% Enemy Speed|of their speed|slow(s|ed)\b.*(enem|by \d+%)|enem.*\bslow(s|ed)\b"
PROTECTION = r"block projectiles|gets targeted by enemies instead|Nullifies the damage|do not die when your life reaches 0"
HEALING = r"chance to heal|\bhealing \d|^Restore|^\+\d+ HP recovered|creates a fruit|dropping fruits"
CONSUMABLES = r"consumable|fruit"
TREES = r"\btrees?\b"
CRATES = r"extra item in a crate|dig up a crate"
GATHERING = r"^\+\d+% pickup range|attract a material|collects materials"
TOUGH_ENEMIES = r"take \d+% more damage|damage against (bosses|targets above)|enemy's current health|current enemy HP"
GATHERED = "Makes the materials easier to collect"
NOT_MEASURED = "No drawback, but its benefit is not measured"
EARLY = "Brings materials or experience: the earlier, the better"

# (effect of the character, reason shown, effect of the item). \1 is the number of the effect of the character.
NEEDS = [
    (r"(-\d+%) materials dropped", r"Offsets \1 materials", INCOME),
    (r"Harvesting modifications are reduced by (\d+%)", r"Offsets -\1 Harvesting gains", INCOME),
    (r"(-\d+) Harvesting at the end of a wave", r"Offsets \1 Harvesting per wave", INCOME),
    (r"Damage taken removes materials", "Materials are your health", INCOME),
    (r"(\+\d+%) Items Price", r"Offsets \1 item prices", PRICES),
    (r"(-\d+%) XP Gain", r"Offsets \1 XP Gain", EXPERIENCE),
    (r"(\+\d+%) XP required", r"Offsets \1 XP to level up", EXPERIENCE),
    (r"This character dies in One Hit", "One hit kills you", f"{PROTECTION}|{SLOWER_ENEMIES}"),
    (r"-100% Life Steal$", "Offsets the lost Life Steal", HEALING),
    (r"You take (\d+) damage per second", r"Offsets \1 damage per second", HEALING),
    (r"You can't heal in any way", "Lost health never returns", PROTECTION),
    (r"HP is not restored between waves", "Health stays low between waves", HEALING),
    (r"(\+\d+%) Enemy Speed", r"Offsets \1 Enemy Speed", SLOWER_ENEMIES),
    (r"(\+\d+%) Enemy health", r"Offsets \1 Enemy health", TOUGH_ENEMIES),
    (r"(\+\d+%) Enemy damage", r"Offsets \1 Enemy damage", PROTECTION),
    (r"permanent obscuring fog", "Offsets the fog", r"^Fog visibility"),
    (r"(\+\d+%) Enemies$", r"Suits \1 Enemies", r"every current living enemy|slows down nearby enemies"),
    (r"(\+\d+%) Map Size", r"Suits \1 Map Size", GATHERING),
    (r"can't attack while moving", "Less walking to gather, so more attacks", GATHERING),
    (r"[Pp]ick(ing)? up a material", "Suits the picked up materials", GATHERING),
    (r"More trees spawn", "Suits the extra trees", TREES),
    (r"picking up a consumable|[Cc]onsumables .*explode", "Suits the consumables", CONSUMABLES),
]
USELESS = [
    (r"-\d+ HP recovered from consumables", CONSUMABLES),
    (r"dies in One Hit|can't heal in any way|removes materials instead of HP", rf"{HEALING}|{CONSUMABLES}|HP regeneration"),
    (r"fruits are poisoned", r"creates a fruit|dropping fruits"),
    (r"for every living tree|every current living tree", r"destroys trees|Killing a tree|Trees die"),
    (r"uncollected materials", GATHERING),
    (r"every living enemy at the end of a wave", r"when (they|an enemy) dies?|explode|Burning spreads"),
    (r"-100% of your materials", r"of your materials at the start|Materials you have"),
]
USELESS_IN_ENDLESS = r"stops working at wave 20|^Harvesting increases"   # Harvesting falls after wave 20
HIDDEN = rf"{GATHERING}|^\+\d+ Knockback$|for every current living enemy"
NO_UPGRADES = r"when you level up instead of a stat upgrade"   # experience is measured in upgrades
# Benefits that depend on the way to play, and the words that the reason adds: (effect of the item, condition).
# Tags of benefits that no build is needed for. Any other tag names a stat or a system, such as Explosive or Evolution.
FOR_EVERY_BUILD = {"Exploration", "Economy", "Pickup", "Consumable", "Pet"}
# Benefits that replace something else, so that they can also be a loss, or that need evolved enemies and items.
NO_ATTACK = r"can't equip weapons$|every living enemy at the end of a wave"   # Bull, Beast Master and Pacifist
TRADES = r"are swapped|is replaced by|instead of|-\d+% Enemies|Evol|mutat"
CONDITIONS = [
    (r"of your materials at the start of waves", "Works on the materials that you keep"),
    (r"for every \d+ Materials you have", "Works on the materials that you keep"),
    (r"while standing still", "Works while you stand still"),
    (r"while at maximum health", "Works at full health"),
    (r"less than 50% health", "Works below half of your health"),
    (r"Weapons can no longer be upgraded", "Your weapons then stay at their tier"),
    (r"player is inside its aura", "Works near the pet"),
    (r"until the end of the wave.*|Bonus is lost when taking damage", "Grows during the wave"),
]
DRAWBACK = re.compile(r"^-(?!.*(Enem|Price))|^\+\d+%? (Enem|Items Price|Reroll|Curse)|\b(you take|can't|cannot|can no longer|lost)\b"
                      r"|with 1 HP|with -\d+% HP|additional elite|is capped at its current", re.I)


def said(pattern, effects):
    return any(re.search(pattern, effect) for effect in effects)


def has_drawback(item, character):
    """Does the text of the item, or the character for every item of this tier, take something away?"""
    return any(DRAWBACK.search(e) for e in item["effects"]) or \
        any(found[1].count("I") == int(item["tier"]) for e in character["effects"] if (found := re.match(r"^-\d+.* for every different Tier (I+) item", e)))


def useless(item, character, endless):
    return any(said(rule, character["effects"]) and said(text, item["effects"]) for rule, text in USELESS) \
        or endless and said(USELESS_IN_ENDLESS, item["effects"])


def need(item, character):
    """The effect of the character that this item answers, in a few words."""
    for effect in character["effects"]:
        for rule, reason, text in NEEDS:
            if (found := re.search(rule, effect)) and said(text, item["effects"]):
                return found.expand(reason)
    return None


def raised_again(item, character):
    """The stat that the character lowers and that this item raises, in a few words."""
    for effect in character["effects"]:
        if (found := re.match(r"^(-\d+%?) ([A-Z][A-Za-z ]+?)(?= for every| at the end| when| while|$)", effect)) \
                and said(rf"^\+\d+%? {found[2]}$", item["effects"]):
            return f"Offsets {found[1]} {found[2]}"
    return None


def reason(item, character, measured, raised, endless):
    """Why the page shows an item, with its condition, or None."""
    why = cause(item, character, measured, raised, endless)
    conditions = [words for text, words in CONDITIONS if said(text, item["effects"])]
    return ". ".join([why, *conditions[:1]]) if why else None


def cause(item, character, measured, raised, endless):
    """The first rule that calls for an item, in a few words, or None.

    measured holds the gain of the item and its price, both in tier II upgrades, and says what the measure leaves out.
    raised lists the stats that the build raises, with "Structure" when it relies on structures.
    """
    if useless(item, character, endless) or str(item["limit"]) == "1" and f"You start with 1 {item['name']}" in character["effects"]:
        return None
    gain, price, kind = measured.gain, measured.price, measured.kind
    hidden = kind in (AT_LEAST, UNKNOWN) or said(HIDDEN, item["effects"]) \
        or said(NO_UPGRADES, character["effects"]) and said(EXPERIENCE, item["effects"])
    if gain > -tune.SMALL_LOSS or hidden and gain > -tune.MOST_LOSS:
        if answer := need(item, character) or gain > -tune.SMALL_LOSS and raised_again(item, character):
            return answer
        if common := sorted(set(item["tags"]) & set(character["tags"])):
            return " and ".join(common[:2]) + " tag"
        if "Structure" in raised and "Structure" in item["tags"]:
            return "Suits the structures of the build"
    if gain > tune.LEAST_GAIN and kind != UNKNOWN:
        if gain >= price and kind != AT_MOST:
            return EARLY if measured.income else "Worth its price"
        if gain >= tune.FREE_SHARE * price and not has_drawback(item, character):
            return EARLY if measured.income else "A gain without a drawback"
    if hidden and gain > -tune.MOST_LOSS and not has_drawback(item, character):
        if said(f"{INCOME}|{PRICES}|{EXPERIENCE}|{CRATES}", item["effects"]):
            return EARLY
        if said(f"{PROTECTION}|{SLOWER_ENEMIES}", item["effects"]):
            return "Protects every build, without a measure"
        if common := [s for s in raised if s in item["tags"]]:
            return f"Suits the {common[0]} of the build"
        if said(GATHERING, item["effects"]):
            return GATHERED
        if set(item["tags"]) <= FOR_EVERY_BUILD and float(item["price"] or 0) > 1 and not said(TRADES, item["effects"]) \
                and not (said(NO_ATTACK, character["effects"]) and said(r"^Attacks have", item["effects"])):
            return NOT_MEASURED
    return None
