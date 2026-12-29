"""Items that help a character although the calculation cannot measure them, and the reason to buy each one.

Three tables, to read and to correct by hand:
  GIVES   what each item brings, in a few words. An item can also need a stat, a mode or a kind of build.
  NEEDS   weaknesses and rules of the characters, and the items that offset them, best first.
  TAGS    item tags of the characters, and the items that serve them, best first.
Lower values of a stat, such as -40% Damage, are not in NEEDS: the calculation finds the best item that raises the stat.
"""
import re

MOST = 5              # items that take turns with the other lists for the first places
MORE = 6              # items kept after them
FROM_WEAKNESSES = 3   # of which weaknesses, when tags can fill the other places

GIVES = {
    "Adrenaline": "Can heal when you dodge",
    "Alien Tongue": "Longer pickup range",
    "Baby Elephant": "Luck deals damage on pickup",
    "Baby Gecko": "Attracts materials",
    "Baby with a Beard": "Dead enemies fire bullets",
    "Bag": "+15 materials per crate",
    "Barricade": "+8 Armor while standing still",
    "Bean Teacher": "+50% XP Gain",
    "Black Belt": "+25% XP Gain",
    "Campfire": "Clears the fog",
    "Candle": "Clears the fog",
    "Chameleon": "+20% Dodge while standing still",
    "Community Support": "Attack Speed for every enemy",
    "Coral": "+10 HP Regeneration while standing still",
    "Coupon": "-5% item prices",
    "Crown": "Harvesting grows faster",
    "Cute Monkey": "Can heal on material pickup",
    "Cyberball": "Luck deals damage on kills",
    "Dangerous Bunny": "One free reroll per shop",
    "Doc Moth": "Doubles healing near it",
    "Extra Stomach": "Max HP from consumables",
    "Eyepatch": "Critical hits pierce",
    "Garden": "A fruit every 15 seconds",
    "Hunting Trophy": "Materials from critical kills",
    "Ice Cube": "+10% damage after an elemental hit",
    "Jellyshield": "Blocks projectiles",
    "Lantern": "Clears the fog",
    "Lemonade": "+1 HP per consumable",
    "Little Frog": "Longer pickup range",
    "Lootworm": "Collects materials for you",
    "Lumberjack Shirt": "Trees die in one hit",
    "Medical Turret": "Heals you",
    "Metal Detector": "Can double materials",
    "Piggy Bank": "+20% of saved materials",
    "Plastic Explosive": "Larger explosions",
    "Pocket Factory": "Trees become turrets",
    "Recycling Machine": "+35% materials from recycling",
    "Regeneration Potion": "Doubles regeneration at low health",
    "Rip and Tear": "Dead enemies can explode",
    "Riposte": "Dodging deals damage",
    "Scapegoat": "Draws the enemies away",
    "Scar": "+20% XP Gain",
    "Sifd's Relic": "Attracts all materials",
    "Silver Bullet": "+25% damage to bosses and elites",
    "Smelly Rafflesia": "Enemies can take 25% more damage",
    "Snail": "-8% Enemy Speed",
    "Snake": "Burning spreads",
    "Snowball": "Elemental items give +1 more",
    "Spicy Sauce": "Consumables can explode",
    "Statue": "+40% Attack Speed while standing still",
    "Tentacle": "Can heal on critical kills",
    "Treasure Map": "Can add an item to a crate",
    "Tree": "More trees",
    "Ugly Tooth": "Hits slow the enemies",
    "Wandering Bot": "Slows nearby enemies",
    "Weird Food": "+2 HP per consumable",
}
# Stat that the build must raise, because the effect of the item depends on it.
REQUIRES = {"Baby with a Beard": "Ranged Damage", "Eyepatch": "Crit Chance", "Hunting Trophy": "Crit Chance", "Ice Cube": "Elemental Damage",
            "Rip and Tear": "Melee Damage", "Riposte": "Melee Damage", "Snake": "Elemental Damage", "Snowball": "Elemental Damage",
            "Tentacle": "Crit Chance"}
NOT_IN_ENDLESS = {"Crown", "Piggy Bank"}   # Harvesting falls after wave 20, and Piggy Bank stops working

INCOME = ("Bag", "Lootworm", "Metal Detector", "Hunting Trophy", "Piggy Bank")
EXPERIENCE = ("Scar", "Bean Teacher", "Black Belt")
SLOWER_ENEMIES = ("Snail", "Ugly Tooth", "Wandering Bot")
PROTECTION = ("Scapegoat", "Jellyshield")
CONSUMABLES = ("Lemonade", "Weird Food", "Garden", "Extra Stomach", "Spicy Sauce")
HEALING = ("Medical Turret", "Cute Monkey", "Garden", "Lemonade")

# (effect of the character, reason shown, items). \1 is the number of the effect.
NEEDS = [
    (r"(-\d+%) materials dropped", r"Offsets \1 materials", INCOME),
    (r"Harvesting modifications are reduced by (\d+%)", r"Offsets -\1 Harvesting gains", INCOME),
    (r"(-\d+) Harvesting at the end of a wave", r"Offsets \1 Harvesting", INCOME),
    (r"Damage taken removes materials", "Materials are your health", INCOME),
    (r"(\+\d+%) Items Price", r"Offsets \1 item prices", ("Coupon", "Recycling Machine", "Dangerous Bunny")),
    (r"(-\d+%) XP Gain", r"Offsets \1 XP Gain", EXPERIENCE),
    (r"(\+\d+%) XP required", r"Offsets \1 XP to level up", EXPERIENCE),
    (r"This character dies in One Hit", "One hit kills you", (*PROTECTION, *SLOWER_ENEMIES)),
    (r"-100% Life Steal$", "Offsets the lost Life Steal", HEALING),
    (r"You take (\d+) damage per second", r"Offsets \1 damage per second", HEALING),
    (r"You can't heal in any way", "Lost health never returns", PROTECTION),
    (r"HP is not restored between waves", "Health stays low between waves", HEALING),
    (r"(\+\d+%) Enemy Speed", r"Offsets \1 Enemy Speed", SLOWER_ENEMIES),
    (r"(\+\d+%) Enemy health", r"Offsets \1 Enemy health", ("Smelly Rafflesia", "Ice Cube", "Silver Bullet")),
    (r"(\+\d+%) Enemy damage", r"Offsets \1 Enemy damage", PROTECTION),
    (r"permanent obscuring fog", "Offsets the fog", ("Campfire", "Candle", "Lantern")),
    (r"(\+\d+%) Enemies$", r"Suits \1 Enemies", ("Community Support", "Wandering Bot")),
    (r"(\+\d+%) Map Size", r"Suits \1 Map Size", ("Lootworm", "Alien Tongue", "Little Frog")),
]
TAGS = {
    "Consumable": CONSUMABLES,
    "Exploration": ("Tree", "Lumberjack Shirt", "Bag", "Pocket Factory"),
    "Structure": ("Pocket Factory", "Medical Turret", "Garden", "Wandering Bot"),
    "Pickup": ("Baby Gecko", "Sifd's Relic", "Alien Tongue", "Cute Monkey"),
    "Economy": ("Coupon", "Bag", "Recycling Machine", "Dangerous Bunny"),
    "Luck": ("Cyberball", "Baby Elephant", "Bag", "Treasure Map"),
    "Harvesting": ("Crown",),
    "XP Gain": EXPERIENCE,
    "Explosive": ("Plastic Explosive", "Rip and Tear"),
    "Crit Chance": ("Hunting Trophy", "Tentacle", "Eyepatch"),
    "Stand Still": ("Statue", "Barricade", "Chameleon", "Coral"),
    "Dodge": ("Adrenaline", "Riposte"),
    "Elemental Damage": ("Snake", "Snowball", "Ice Cube"),
    "HP Regeneration": ("Regeneration Potion", "Doc Moth"),
    "Life Steal": ("Doc Moth",),
    "Pet": ("Doc Moth", "Jellyshield", "Scapegoat", "Wandering Bot"),
    "Less Enemy Speed": SLOWER_ENEMIES,
    "More Enemies": ("Community Support", "Wandering Bot"),
    "Max HP": ("Extra Stomach", "Spicy Sauce"),
    "Melee Damage": ("Rip and Tear", "Riposte"),
    "Ranged Damage": ("Baby with a Beard",),
}
# Items that would not help these characters, or would work against them.
USELESS = {
    "Vampire": {*CONSUMABLES},                                      # -100 HP recovered from consumables
    "Golem": {*HEALING, *CONSUMABLES, "Doc Moth", "Tentacle"},      # cannot heal
    "Droid": {*HEALING, *CONSUMABLES, "Doc Moth", "Tentacle"},      # loses materials instead of health
    "Wounded": {*HEALING, *CONSUMABLES, "Doc Moth", "Tentacle"},    # dies in one hit
    "Cryptid": {"Lumberjack Shirt", "Lootworm", "Pocket Factory"},  # earns from living trees
    "Druid": {"Garden"},                                            # a third of the fruits are poisoned
    "Builder": {"Lootworm", "Baby Gecko", "Sifd's Relic", "Alien Tongue", "Little Frog"},   # its turret eats the materials left
    "Pacifist": {"Spicy Sauce", "Snake"},                           # earns from living enemies
    "Entrepreneur": {"Piggy Bank"},                                 # loses its materials at each wave
}


def need(effect):
    """What this effect of a character calls for: (reason, items), or None."""
    for pattern, reason, items in NEEDS:
        if found := re.search(pattern, effect):
            return found.expand(reason) + pace(effect), items
    return None


def pace(effect):
    """Words that end a reason when the effect grows."""
    return " per wave" if "at the end of a wave" in effect else " per level" if "when you level up" in effect else ""


def choose(offsets, tags, usable, fresh):
    """The items to show: [(item, reason)]. One item for each weakness, then one for each tag, then second choices.

    offsets and tags are lists of (reason, items). usable tells whether this build can buy an item,
    and fresh whether the other lists leave it out.
    """
    picked, reasons = [], {}

    def take(groups, limit):
        for rank in range(max((len(items) for _, items in groups), default=0)):
            for reason, items in groups:
                left = [i for i in items if usable(i) and i not in reasons]
                if len(picked) >= limit or not left or sum(r == reason for r in reasons.values()) > rank:
                    continue
                reasons[left[0]] = reason
                picked.append(left[0])

    # A first turn gives one item to each reason, before any reason receives a second one.
    take(offsets, FROM_WEAKNESSES if any(usable(i) for _, items in tags for i in items) else MOST)
    take(tags, MOST)
    take(offsets, MOST)
    # The next ones come from the needs without an item, then from the second choices, without what the other lists show.
    can_buy, usable = usable, lambda name: can_buy(name) and fresh(name)
    served = set(reasons.values())
    take([group for group in offsets + tags if group[0] not in served], MOST + MORE)
    take(offsets + tags, MOST + MORE)
    return [(item, reasons[item]) for item in picked]


LEFT_OUT = {}
