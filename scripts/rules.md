# Calculation rules

The builds come from a calculation on the game statistics. They have not been tested in the game. The constants are at the top of `generate_builds.py`, and the effects of each character are in `characters.py`.

## Method

No build is copied from another guide. The calculation has four steps:

1. The effects of the character become numbers, in `characters.py`.
2. Weapons are compared by their damage per second, on one enemy and on a group of three.
3. The most useful tier II upgrade is added, one at a time, up to the last wave measured.
4. Items are compared by everything they add and remove, for their price.

The score of a build multiplies its damage by its survival. In Endless, survival counts less after wave 20. For Danger 5, it is measured at waves 5, 14 and 20, with tier I, III and IV weapons. The page shows the strength of each build in percent of the strongest one, overall and at each of these waves. At a wave, a build is strong from 90% of the best build of the character, average from 75% and weak below.

The builds of a character use different weapons. When the third build falls below 75% of the first, it can share one weapon with one other build, if this makes it stronger. A third build that stays below 75% is left out.

## Formulas

The statistics come from the game files, except where a source is named.

| Value | Formula |
| --- | --- |
| Hit | (base damage + share of each damage stat) × (1 + % Damage) |
| Critical hits | 1 + Crit Chance × (critical factor − 1) |
| Damage per second | hit × critical hits × projectiles × copies ÷ seconds between two attacks |
| Damage on a group | damage per second × enemies hit |
| Damage taken, positive Armor | 1 ÷ (1 + Armor ÷ 15) |
| Damage taken, negative Armor | (15 − 2 × Armor) ÷ (15 − Armor) |
| Survival | (Max HP + healing per second × 10) ÷ damage taken ÷ (1 − Dodge) |
| Value at one wave | √(damage per second × damage on a group) × survival |
| Strength | geometric mean, over the three waves, of value ÷ value of the best build |

The [Armor](https://brotato.wiki.spellsandguns.com/Armor) page of the Brotato Wiki gives the damage taken. The seconds between two attacks follow the explanation of mojimoon, listed in the sources of the README. Attack Speed shortens the cooldown, down to 2 frames, and the animation separately. A negative Attack Speed multiplies the cooldown by 1 + its absolute value.

## Caps

Dodge stops at 60%. The cap is 90% for Ghost, 70% for Cryptid and 20% for Sailor. Life Steal heals 10 HP per second at most. No upgrade is spent above a cap. The damage of the Railgun grows with Dodge: the calculation supposes that it stops at the cap too.

## Endless

The builds of Endless follow the same method and are measured at waves 20, 30 and 40. The two bosses appear together on each of these waves. The upgrades bought at waves 5 and 14 carry over, but these waves do not count in the score.

The formulas come from the [Endless Mode](https://brotato.wiki.spellsandguns.com/Endless_Mode), [Materials](https://brotato.wiki.spellsandguns.com/Materials) and [Experience](https://brotato.wiki.spellsandguns.com/Experience) pages of the Brotato Wiki.

| Value after wave 20 | Formula | Wave 30 | Wave 40 |
| --- | --- | --- | --- |
| Endless factor | n × (n + 1) ÷ 200 × (2 + 0.2 × waves after 35), where n is the number of waves after 20 | 1.10 | 6.30 |
| Enemy damage | × (1 + factor) | × 2.1 | × 7.3 |
| Enemy health | × (1 + 2.25 × factor) | × 3.5 | × 15.2 |
| Prices | × (1 + factor ÷ 5) | × 1.22 | × 2.26 |
| Chance of a material per enemy | 100% − 1.5% per wave, 50% at least | 55% | 50% |

Enemy damage and health multiply the result of every build equally. They do not change the order of the builds, except through healing and the weights below.

### Weight of damage and survival

After wave 20, the health of the enemies grows faster than their damage, and one hit ends up taking all the health of the character. The weight of health, Armor and healing then falls. Damage and Dodge keep a weight of 1.

| Wave | Weight of health, Armor and healing | Damage compared with them |
| --- | --- | --- |
| 20 | 1 | 1 to 1 |
| 30 | 2 ÷ 3 | 1.5 to 1 |
| 40 | 1 ÷ 2 | 2 to 1 |

The formula is 1 ÷ (1 + waves after 20 ÷ 20). The weights are a choice, not a value of the game. Pacifist deals no damage, so its survival keeps its whole weight.

Max HP still counts in the damage of the weapons that use it, such as Excalibur and Potato Thrower. Speed has no value in survival, because no formula links it to the hits avoided.

### Giant Belt and Tardigrade

The value of these two items depends on the enemies. Giant Belt removes a part of the current health of an enemy, and Tardigrade cancels one hit. They are judged in three steps, in both modes:

1. The bans and limits of the game apply. Tardigrade is also left out when the character loses health every second, because each loss breaks one protection, according to its [wiki page](https://brotato.wiki.spellsandguns.com/Tardigrade). The sources are Blood Donation, Bloody Hand, Magma Boots, Scythe and the character Sick.
2. The item must add more to the score than the tier II upgrades of the same base price. An upgrade is worth 37 materials: this is the median of the 73 items that only change stats. Giant Belt costs 110 materials, or 3 upgrades. Tardigrade costs 50 materials, or 1.4 upgrades.
3. The item must pass this test against each of three enemies: Baby Alien (low health), Helmet Alien (strong hits) and Bruiser (high health). Its lowest value then ranks it among the other items.

On Danger 5, Tardigrade is one of the key items when it passes the test. In Endless, it passes for almost every build. A note above the key items recommends it to these builds, and the next item takes its place in the list. A build that loses health every second shows it among the items to avoid. Nothing appears for Bull and Sick, because the game bans the item for them.

The base values come from the [Enemies](https://brotato.wiki.spellsandguns.com/Enemies) page of the wiki. Health and damage are (base + growth × (wave − 1)) × 1.4 for Danger 5, then multiplied by the Endless values above after wave 20. Like the other items, they are judged at the last wave measured:

| Enemy | Health, base and growth | Damage, base and growth | Health at wave 20 | Damage at wave 20 | Health at wave 40 | Damage at wave 40 |
| --- | --- | --- | --- | --- | --- | --- |
| Baby Alien | 3 + 2 | 1 + 0.6 | 57 | 17 | 1,721 | 249 |
| Helmet Alien | 8 + 4 | 1 + 1 | 118 | 28 | 3,484 | 409 |
| Bruiser | 20 + 11 | 2 + 0.85 | 321 | 25 | 9,539 | 359 |

- Giant Belt: a critical hit also removes 10% of the current health. The gain is the time saved to kill the enemy, and a kill takes at least one attack. The effect is multiplied by 5 ÷ Endless factor, 1 at most. This formula was deduced from the table of the [Giant Belt](https://brotato.wiki.spellsandguns.com/Giant_Belt) page, and gives 79% at wave 40. The 1% against bosses and elites is not counted.
- Tardigrade: the hits that the character can take are health and healing ÷ damage of a hit after Armor, rounded up. Tardigrade adds one hit. Dodge applies apart. Because of the rounding, a small change of health can change the value of the item.

### Items

An item is worth what it adds to the score at the last wave, for its price. This choice comes after the weapons and the upgrades, so it never changes the strength or the order of the builds.

### Items for structures

- Pile of Books: structures use the Crit Chance of the character. Their own Crit Chance is 0% and their critical factor is 2. Sources: [Pile of Books](https://brotato.wiki.spellsandguns.com/Pile_of_Books) page of the wiki and game files.
- Improved Tools: half of the Attack Speed is added to the speed of the structures. At +100% Attack Speed, turrets attack 50% faster. Source: [Improved Tools](https://brotato.wiki.spellsandguns.com/Improved_Tools).
- Clockwork Wasp: +10% speed for the structures.
- Bot-O-Mine: its shots and its mines follow Engineering, % Damage and Crit Chance, at the speed of the structures. Source: [Bot-O-Mine](https://brotato.wiki.spellsandguns.com/Bot-O-Mine).

The first three items are judged with the structures already recommended to the build, one copy of each.

### Items with several effects

- An effect that depends on another stat, such as +1% Damage for every 1% Speed, follows the stats of the build.
- A benefit without a figure to compare, such as a longer pickup range, counts for nothing. The item is then worth at least its other effects. It never appears under “Avoid”.
- An item with a harmful effect that the calculation cannot measure, such as stronger enemies, is not judged.
- An item that brings the weapons under their minimum reach is not recommended.
- Esty's Couch is not judged. Its healing grows with the Speed that it removes, and the calculation does not measure the risk of a very low Speed.

### Helpful items

The calculation cannot measure materials, experience, consumables or slower enemies. `helpful_items.py` therefore links the weaknesses, the special rules and the item tags of each character to items. The choice of these items is made by hand, from the effects written in the game. They are outside the score.

- Up to five items appear, with at most three for the weaknesses when tags can fill the other places.
- For a lowered stat, such as -40% Damage, the item is the one that raises this stat the most for its price. Nothing appears when a key item already raises it.
- An item is left out when the character cannot buy it, does not benefit from it, or loses more than one tier II upgrade with its drawbacks.

## Assumptions of Endless

The calculation of Endless adds these assumptions:

- The same fight does more damage, so it leaves less time to heal. The ten seconds of healing are divided by 1 + factor.
- The enemies of a wave stay as many as on wave 20. The levels then follow the experience of the materials that they drop: level 26 at wave 30 and level 30 at wave 40.
- The value of the items bought follows the materials and the prices: 32 tier II upgrades at wave 30 and 37 at wave 40.
- The items that grow with each wave or each level, such as Vigilante Ring, are bought at wave 20. Their value counts the 20 waves until wave 40.
- Harvesting has no value, because it falls by 20% after each wave from wave 20.
- Creature and Mad Scientist gain no more experience from wave 21, because they lose 5% XP Gain after each wave.
- The shorter pause between two hits, the faster enemies and the additional elites are not counted.

## Assumptions

- The character gains about one level per wave until wave 20. The gain changes with the experience effects of the character.
- A thrust hits two enemies of a group. A sweep or an explosion hits three.
- A third of the projectiles hit when they leave in all directions.
- The score counts ten seconds of healing.
- “Damage modifications” cover % Damage, Melee Damage, Ranged Damage and Elemental Damage.
- A projectile bounces first, then pierces, and stops after three enemies. Each step loses the share of damage that the game gives to the weapon. An explosion counts once per projectile.
- From wave 14, Ricochet, Bandana or Sharp Bullet can replace three tier II upgrades, once each, for builds with ranged weapons. The pets of Beast Master follow the same rule.
- Structures are supposed to reach the enemies all the time. Their place on the map is not counted.
- The Boomerang throws at its normal attack rate, without waiting for its return. The hits on the way back are not counted.

The “Calculation” section of each build names the character effects that the calculation supposes or leaves out.

## Characters with special rules

- A change to stat gains also applies to the effects of the start. The -400% Damage of Renegade is worth -80%, and the -100% Attack Speed of Dwarf is worth -50%.
- Bull explodes once per second. The item Blood Donation gives this rate, according to the [Bull](https://brotato.wiki.spellsandguns.com/Bull) page of the Brotato Wiki.
- Beast Master fights with Ratzilla and one copy of each pet bought. A pet gains half of each damage stat, which is a supposition.
- Cyborg fights half of the wave with Ranged Damage and the other half with Engineering.
- Pacifist is ranked by survival only.
- Jack gives 75% of the score to single enemies, because 70% fewer enemies appear.
- Arms Dealer is ranked by upgrades, because every shop destroys the weapons.

## Checks

`check_builds.py` checks the names, the number of weapons and the order of the builds. `check_model.py` checks negative Armor, the enemies hit by each weapon, the Dodge cap, the Endless factor, the values of the three enemies, the effect of Giant Belt, the self-damage with Tardigrade, and the items for structures.
