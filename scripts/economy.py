"""Materials, experience, trees, crates and consumables of a run on Danger 5, wave by wave.

Sources: pages "Materials", "Experience", "Trees", "Loot Crate", "Luck", "Shop" and "Waves" of the Brotato Wiki.
One level per wave is supposed: a wave then gives (wave + 2)² materials, and as much experience.
"""
from functools import lru_cache

ITEM_PRICE = 37        # base price of a typical item, in a crate
CHANCES = ((2, 0.06, 0.6), (4, 0.02, 0.25), (8, 0.0023, 0.08))    # first wave, chance per wave and highest chance of tiers II to IV
FIXED_TIERS = {1: 0.5, 5: 1, 10: 1.5, 15: 1.5, 20: 1.5}           # value of the upgrades of these levels, whose tier is known
TIER_VALUES = (0.5, 1, 1.5, 2)                                    # value of a tier I to IV upgrade, compared with tier II


def seconds(wave):
    return 90 if wave == 20 else min(60, 15 + 5 * wave)


def price(wave, base):
    return base + wave + base * wave / 10


def reroll_price(wave, times):
    return int(0.75 * wave) + max(1, int(0.4 * wave)) * times


def materials(wave):
    return (wave + 2) ** 2


def kills(wave):
    """Each enemy is supposed to be worth one material, and drops it less and less often."""
    return materials(wave) / (1 if wave < 5 else 1 - 0.015 * wave)


def trees_destroyed(wave, more):
    """Trees of a wave. They appear every 10 seconds, and all of them are supposed to be destroyed."""
    return (0.5 + more * 0.33) * (seconds(wave) // 10 - (seconds(wave) % 10 == 0))


def tiers(wave, luck):
    """Chances of tiers I to IV at a wave or at a level."""
    second, third, fourth = (min(most, chance * (wave - first + 1) * max(0, 1 + luck / 100)) if wave >= first else 0
                             for first, chance, most in CHANCES)
    third = max(0, third - fourth)
    second = max(0, second - third - fourth)
    return 1 - second - third - fourth, second, third, fourth


def upgrade_size(level, luck):
    """Average value of the upgrade of a level, compared with a tier II upgrade."""
    return FIXED_TIERS.get(level) or sum(c * v for c, v in zip(tiers(max(1, level), luck), TIER_VALUES))


@lru_cache(maxsize=None)
def tree_crates(trees, luck):
    """Crates of the trees of a wave. Each crate makes the next one less likely."""
    chances, whole = {0: 1.0}, int(trees)
    for i in range(whole + 1):
        share, after = 1 if i < whole else trees - whole, {}
        for found, chance in chances.items():
            crate = min(1, 0.2 * max(0, 1 + luck / 100) / (1 + found)) * share
            after[found + 1] = after.get(found + 1, 0) + chance * crate
            after[found] = after.get(found, 0) + chance * (1 - crate)
        chances = after
    return sum(found * chance for found, chance in chances.items())


def loot_aliens(wave):
    return 0.1 * (1 + (seconds(wave) - 25) // 15) if seconds(wave) > 25 else 0


def crates(wave, trees, luck):
    from_enemies = kills(wave) * 0.0001 * max(0, 1 + luck / 100) ** 2
    return tree_crates(round(trees_destroyed(wave, trees), 4), round(luck)) + loot_aliens(wave) + from_enemies


def crate_value(wave):
    """A crate is worth the recycling of what it holds. An item that you keep is worth more."""
    return 0.25 * price(wave, ITEM_PRICE)


def consumables(wave, trees, luck):
    """One per tree, and one for 100 enemies killed."""
    return trees_destroyed(wave, trees) + kills(wave) * 0.01 * max(0, 1 + luck / 100)


def level_reached(experience):
    """Level n+1 needs (n+3)² experience."""
    level = 0
    while experience >= (level + 3) ** 2:
        experience -= (level + 3) ** 2
        level += 1
    return level + experience / (level + 3) ** 2
