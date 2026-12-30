"""Constants of the calculation that can be adjusted. The formulas are in generate_builds.py."""

# Survival
HEALING_SECONDS = 12               # healing counted in the effective health
BURST_DAMAGE_V5 = 15               # damage of one strong hit on Danger 5, at waves 5, 14 and 20
BURST_DAMAGE_V14 = 25
BURST_DAMAGE_V20 = 40
SPEED_EVASION_WEIGHT = 0.5         # share of Speed that avoids hits
SPEED_LIMITS = (-0.3, 0.5)         # Speed that counts, as a share
MELEE_RANGE_SAFETY = 0.10          # share of Range that avoids hits with melee weapons
MELEE_RANGE_LIMITS = (-0.5, 1.0)

# Damage
RANGE_UPTIME_OFFSET = 120          # ranged weapons shoot during reach / (reach + this number) of the time
MELEE_RANGE_TARGETS = 0.15         # more enemies hit by melee weapons for each 100 of reach

# Weight of damage in the score, until each of these waves on Danger 5. Survival has the rest
DAMAGE_WEIGHTS = {5: 0.70, 14: 0.55, 20: 0.45}

# Weight of the next hard wave in the value of an item or an upgrade. Wave 20 has the rest
TARGET_WAVE_WEIGHTS = {5: 0.60, 9: 0.50, 14: 0.35, 20: 0.00}

# Simulated shops
UPGRADE_PRICE = 73.67              # base price of a tier II upgrade: the materials of waves 10 to 19 then pay 14 of them
ITEM_BUDGET = 0.5                  # share of the materials spent on items. The rest pays the weapons and the rerolls
ITEM_SLOT_CHANCE = 0.65            # chance that a slot of the shop holds an item, and not a weapon
MOST_COPIES = {1: 3, 2: 2, 3: 1, 4: 1}    # copies bought of an item, by tier
REROLLS = 2                        # in each shop
WEAPON_RUNS = 200                  # simulated runs that count the copies of a late weapon
RUNS = 100                         # simulated runs for one build
KEY_ITEMS = 8
TIER_WAVES = {1: 5, 2: 10, 3: 14, 4: 17}   # shop where every item of a tier is compared, for the lists by tier
TIER_RUNS = 20                     # first runs that make this comparison
MORE_ITEMS = 16                    # other items with a gain, kept to fill the shop grid
LEAST_GAIN = 1e-3                  # smallest gain that counts, in tier II upgrades
FREE_SHARE = 0.25                  # share of its price that an item without a drawback must bring
MOST_LOSS = 2                      # tier II upgrades that the drawbacks of an item can cost when its benefit has no measure
SMALL_LOSS = 0.5                   # largest measured loss, in tier II upgrades, of an item that suits the character
