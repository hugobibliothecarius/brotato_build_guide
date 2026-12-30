"""Enemies of each wave on Danger 5, and the damage that a weapon loses on enemies that are already dying.

The waves are those of Crash Zone, the zone of the base game. The two other zones have no published list for Danger 5.
Sources:
  health          https://brotato.wiki.spellsandguns.com/Enemies
  enemies per wave https://teemo.dev/game-design/brotato/wiki/waves/ (pages Wave 1 to Wave 20, game 1.1.15.4)
  waves of Endless https://teemo.dev/game-design/brotato/systems/enemy-scaling-danger-and-endless/
"""
import math
from functools import lru_cache

# Health at wave 1 and health gained per wave, before Danger 5.
HEALTH = {"Baby Alien": (3, 2), "Chaser": (1, 1), "Spitter": (8, 1), "Charger": (4, 2.5), "Pursuer": (10, 24),
          "Bruiser": (20, 11), "Buffer": (20, 3), "Fly": (15, 4), "Healer": (10, 8), "Helmet Alien": (8, 4),
          "Fin Alien": (12, 2), "Spawner": (10, 1), "Junkie": (5, 5), "Horned Bruiser": (30, 22),
          "Horned Charger": (12, 5), "Slasher Egg": (5, 3), "Tentacle": (100, 20)}
JUNKIES = 3   # left by a Spawner when it dies
ONCE = 0      # number of repeats of a group that appears once

# Groups of each wave: enemy, average number, first second, seconds between two groups,
# then, when they exist: seconds removed after each group, least seconds between two groups, number of repeats.
GROUPS = {
    1: [("Baby Alien", 4.5, 1, 3)],
    2: [("Chaser", 3.5, 1, 3), ("Baby Alien", 4.5, 10, 5)],
    3: [("Baby Alien", 5.5, 1, 3), ("Chaser", 3.5, 10, 7, 1, 3), ("Charger", 2, 15, 1, 0, 1, ONCE), ("Fly", 1, 10, 1, 0, 1, ONCE),
        ("Charger", 2, 10, 5)],
    4: [("Spitter", 2, 1, 5), ("Baby Alien", 6.5, 4, 3), ("Spitter", 2, 25, 7), ("Fly", 2, 15, 1, 0, 1, ONCE),
        ("Helmet Alien", 2, 3, 5, 1, 3)],
    5: [("Baby Alien", 8, 1, 4), ("Chaser", 3.5, 3, 5, 1, 2), ("Spitter", 1.5, 25, 6), ("Charger", 2, 15, 4), ("Chaser", 1.5, 7, 8),
        ("Horned Charger", 1, 15, 8)],
    6: [("Charger", 4.5, 1, 5, 1, 3), ("Chaser", 3.5, 3, 3, 1, 2), ("Baby Alien", 5.5, 25, 5, 1, 2), ("Fly", 2.5, 15, 5),
        ("Horned Charger", 1, 10, 8)],
    7: [("Baby Alien", 6.5, 1, 2), ("Charger", 6, 10, 5), ("Spitter", 2.5, 30, 5), ("Healer", 1, 1, 15), ("Slasher Egg", 1.5, 3, 10)],
    8: [("Bruiser", 3, 1, 8, 1, 6), ("Spitter", 1.5, 2, 3, 1, 2), ("Baby Alien", 3, 5, 6, 1, 1), ("Horned Bruiser", 1, 30, 1, 0, 1, ONCE),
        ("Horned Bruiser", 1, 15, 8, 0, 8, 6)],
    9: [("Chaser", 6.5, 1, 2, 1, 1), ("Charger", 2.5, 10, 3), ("Bruiser", 2.5, 22, 8), ("Fin Alien", 2.5, 3, 5), ("Fin Alien", 3.5, 3, 5)],
    10: [("Baby Alien", 8.5, 1, 2), ("Bruiser", 2.5, 5, 8, 1, 5), ("Charger", 2, 20, 5, 1, 2), ("Chaser", 4.5, 30, 3, 1, 2),
         ("Helmet Alien", 3.5, 20, 12), ("Chaser", 2, 30, 3, 1, 2)],
    11: [("Pursuer", 2.5, 1, 5), ("Baby Alien", 3.5, 3, 6, 1, 1), ("Charger", 3, 5, 3), ("Spitter", 2.5, 25, 3), ("Fly", 3.5, 12, 10),
         ("Pursuer", 1, 3, 10)],
    12: [("Chaser", 10, 1, 2, 0, 2, 10), ("Pursuer", 1, 5, 5), ("Bruiser", 2, 15, 5), ("Charger", 2.5, 25, 3, 1, 1),
         ("Baby Alien", 3.5, 25, 3, 1, 1), ("Healer", 1, 3, 10), ("Baby Alien", 2.5, 15, 8), ("Bruiser", 1, 15, 8)],
    13: [("Helmet Alien", 8, 1, 4, 1, 2), ("Spitter", 2.5, 4, 8, 1, 4), ("Baby Alien", 4.5, 8, 5), ("Bruiser", 1.5, 30, 5, 1, 4),
         ("Horned Bruiser", 1, 30, 5, 1, 4), ("Fly", 3.5, 8, 5), ("Tentacle", 2, 8, 8)],
    14: [("Spawner", 2, 1, 8, 1, 4), ("Helmet Alien", 5, 2, 5, 1, 3), ("Baby Alien", 6, 15, 5, 1, 2), ("Bruiser", 2, 40, 10, 1, 4),
         ("Junkie", 1.5, 22, 6), ("Healer", 1, 5, 8), ("Spawner", 1.5, 8, 8)],
    15: [("Baby Alien", 8, 1, 5, 1, 3), ("Spawner", 1.5, 1, 5, 1, 3), ("Helmet Alien", 6, 2, 3), ("Spitter", 2, 8, 3),
         ("Baby Alien", 3, 12, 5, 1, 2), ("Fin Alien", 1.5, 20, 5, 1, 2), ("Junkie", 1, 35, 6, 1, 5), ("Tentacle", 1.5, 10, 15),
         ("Slasher Egg", 1, 5, 12)],
    16: [("Buffer", 2, 1, 4), ("Helmet Alien", 10, 1, 4), ("Baby Alien", 5, 5, 5, 1, 4), ("Fin Alien", 3, 20, 3, 1, 1),
         ("Horned Bruiser", 1, 32, 3), ("Bruiser", 1, 32, 3), ("Healer", 1, 20, 5), ("Helmet Alien", 3.5, 3, 6)],
    17: [("Pursuer", 3.5, 1, 3), ("Pursuer", 1.5, 4, 10), ("Buffer", 1, 4, 10), ("Spawner", 1.5, 7, 8), ("Fin Alien", 4.5, 30, 5, 1, 1),
         ("Tentacle", 1, 15, 5), ("Helmet Alien", 3.5, 15, 5, 1, 3), ("Baby Alien", 4, 40, 5, 1, 3)],
    18: [("Horned Charger", 6, 1, 3, 1, 2, 10), ("Buffer", 1, 1, 3, 1, 2, 10), ("Helmet Alien", 2.5, 4, 10, 1, 3), ("Helmet Alien", 2.5, 10, 5),
         ("Spitter", 2, 20, 3), ("Spawner", 2, 24, 3, 1, 3), ("Helmet Alien", 2.5, 30, 3, 1, 1), ("Healer", 1.5, 1, 3, 0, 3, 5),
         ("Horned Charger", 5, 1, 3), ("Slasher Egg", 2.5, 40, 5)],
    19: [("Baby Alien", 6, 1, 1), ("Helmet Alien", 3, 4, 1), ("Buffer", 1, 10, 3), ("Horned Bruiser", 2, 15, 5, 1, 4), ("Pursuer", 1, 25, 5),
         ("Helmet Alien", 2, 32, 5, 1, 1), ("Healer", 1, 5, 8), ("Tentacle", 2.5, 5, 8), ("Horned Charger", 3, 30, 5), ("Fin Alien", 4.5, 8, 8)],
    20: [("Baby Alien", 5, 1, 3, 0, 3, 5), ("Helmet Alien", 5, 10, 3, 0, 3, 5), ("Helmet Alien", 5, 15, 3, 0, 3, 5), ("Fin Alien", 5, 20, 1, 0, 1, 5),
         ("Horned Bruiser", 1, 20, 1, 0, 1, 5), ("Spawner", 1, 30, 6, 1, 3), ("Buffer", 1, 30, 6, 1, 3), ("Helmet Alien", 3, 30, 6, 1, 3),
         ("Horned Bruiser", 1, 30, 6, 1, 3)],
}


def duration(wave):
    return 90 if wave == 20 else min(60, 15 + 5 * wave)


def appearances(length, first, pause, shorter=0, least=1, repeats=None):
    """Number of times that a group appears before the end of the wave."""
    second, count = first, 0
    while second < length and (repeats is None or count <= repeats):
        second, count = second + pause, count + 1
        pause = max(least, pause - shorter) if shorter else pause
    return count


@lru_cache(maxsize=None)
def numbers(wave):
    """Number of each enemy during a wave. After wave 20, Endless repeats the waves 11 to 20."""
    if wave > 20:
        return numbers((wave - 11) % 10 + 11)
    found = {}
    for name, size, *times in GROUPS[wave]:
        found[name] = found.get(name, 0) + size * appearances(duration(wave), *times)
    if spawners := found.get("Spawner"):
        found["Junkie"] = found.get("Junkie", 0) + JUNKIES * spawners
    return found


@lru_cache(maxsize=None)
def share_used(step, chance, factor):
    """Share of the damage that is not lost when equal hits kill an enemy. step: 50 × log(hit ÷ health)."""
    hit = math.exp(step / 50)
    mean = hit * (1 + chance * (factor - 1))
    if hit < 0.04:  # many hits: on average, the last one loses half of a hit
        return 1 / (1 + hit * (1 + chance * (factor * factor - 1)) / (1 + chance * (factor - 1)) / 2)
    needed = 0  # average number of hits: sum of the chances that the enemy still lives after n hits
    for n in range(math.ceil(1 / hit) + 1):
        for critical in range(n + 1):
            if (n + critical * (factor - 1)) * hit >= 1 - 1e-9:
                break
            needed += math.comb(n, critical) * chance ** critical * (1 - chance) ** (n - critical)
    return 1 / (needed * mean)


@lru_cache(maxsize=None)
def alive(waves):
    """Health of each enemy of some waves, and its share of all the health. waves: pairs of a wave and a factor on health."""
    found = []
    for wave, stronger in waves:
        kinds = [((HEALTH[name][0] + HEALTH[name][1] * (wave - 1)) * stronger, count) for name, count in numbers(wave).items()]
        total = sum(health * count for health, count in kinds) * len(waves)
        found += [(health, health * count / total) for health, count in kinds]
    return found


@lru_cache(maxsize=None)
def share_kept(step, chance, factor, waves):
    """The same share for all the enemies of some waves. Each enemy counts by its health. step: 50 × log(hit)."""
    return 1 / sum(share / share_used(round(step - 50 * math.log(health)), chance, factor) for health, share in alive(waves))


@lru_cache(maxsize=None)
def share_doubled(step, chance, factor, waves):
    """Share of the hits that deal at least twice the health of the enemy."""
    hit, total, doubled = math.exp(step / 50), 0, 0
    for health, share in alive(waves):
        hits = share / share_used(round(step - 50 * math.log(health)), chance, factor)   # hits spent on this kind of enemy
        total += hits
        doubled += hits * ((1 - chance) * (hit >= 2 * health) + chance * (hit * factor >= 2 * health))
    return doubled / total


def marked_gain(dps, strong, pause, seconds, waves):
    """How much faster enemies die when a hit makes them take more damage for some seconds.

    dps, strong: damage per second before and after the mark. pause: seconds between two marks. The first comes after half of it.
    """
    strong = dps + (strong - dps) * min(1, seconds / pause)
    time = 0
    for health, share in alive(waves):
        first = min(pause / 2, health / dps)
        time += share * (first + (health - dps * first) / strong) / health
    return 1 / (time * dps)
