# Calculation rules

The builds come from a calculation on the game statistics. They have not been tested in the game. The constants that can be adjusted are in `calibration.py`. The effects of each character are in `characters.py`.

## Method

No build is copied from another guide. The calculation has four steps:

1. The effects of the character become numbers, in `characters.py`.
2. Weapons are compared by their damage per second, on one enemy and on a group of three.
3. The most useful tier II upgrade is added, one at a time, up to the last wave measured.
4. Items are judged in simulated runs on Danger 5, and by what they add at wave 40 in Endless.

The score of a build combines its damage and its survival. Their weights change with the wave. For Danger 5, the score is measured at waves 5, 14 and 20, with tier I, III and IV weapons. The page shows the strength of each build in percent of the strongest one, overall and at each of these waves. At a wave, a build is strong from 90% of the best build of the character, average from 75% and weak below.

The builds of a character use different weapons. When the third build falls below 75% of the first, it can share one weapon with one other build, if this makes it stronger. A third build that stays below 75% is left out.

## Late weapons

Some weapons only exist from tier II, III or IV. A build can start with six copies of a weapon and replace some of them by a late weapon of the same class. The build is kept when its score is clearly higher than the score of the six copies alone.

The number of late weapons comes from 200 simulated runs of the shop, in `weapon_shop.py`:

- The chances come from the [Shop](https://brotato.wiki.spellsandguns.com/Shop) page of the Brotato Wiki. They cover the weapons offered, their tier and the weapons of the same class.
- Half of the materials pay the weapons, with two rerolls in each shop.
- The copies of a late weapon are counted at waves 14, 20, 30 and 40, as an average. They are compared with the copies of the first weapon that the same runs gather without any change.
- The late weapons often come late or not at all. Before wave 20, a Combat Shotgun appears in about three runs out of ten.

These runs gather about 16 tier I weapons by wave 20, while six tier IV weapons need 48. The method supposes the same luck for the two weapons, so only the share of the late weapon counts. This is an assumption.

## Formulas

The statistics come from the game files, except where a source is named.

| Value | Formula |
| --- | --- |
| Hit | (base damage + share of each damage stat) × (1 + % Damage) |
| Critical hits | 1 + Crit Chance × (critical factor − 1) |
| Damage per second | hit × critical hits × projectiles × copies ÷ seconds between two attacks |
| Damage on a group | damage per second × enemies hit |
| Reach | base range + Range, or + half of Range for a melee weapon |
| Ranged weapons, time spent shooting | reach ÷ (reach + 120) |
| Melee weapons, enemies hit | × (1 + 0.15 × reach ÷ 100) |
| Damage taken, positive Armor | 1 ÷ (1 + Armor ÷ 15) |
| Damage taken, negative Armor | (15 − 2 × Armor) ÷ (15 − Armor) |
| Hits avoided with Speed | survival × (1 + 0.5 × Speed), with Speed between -30% and +50% |
| Hits avoided with Range | survival × (1 + 0.10 × Range ÷ 100), melee weapons only, with Range between -50 and +100 |
| Healing | 1 + 12 × healing per second ÷ (Max HP + strong hit) |
| Survival | Max HP × healing ÷ damage taken ÷ (1 − Dodge), then the two lines on hits avoided |
| Value at one wave | (√(damage per second × damage on a group))^(2p) × survival^(2 − 2p) |
| Strength | geometric mean, over the three waves, of value ÷ value of the best build |

A character that cannot attack while moving, such as Soldier, has two other rules. Its Speed avoids no hit. Its melee weapons wait for the enemies like ranged weapons, so they hit during reach ÷ (reach + 120) of the time. Both rules are choices, not values of the game.

On Danger 5, p is the weight of damage: 70% until wave 5, 55% until wave 14 and 45% until wave 20. The strong hit is 15 HP at wave 5, 25 at wave 14 and 40 at wave 20. Health must absorb it before any healing. After wave 20, it is multiplied by 1 + the Endless factor. The weights of Speed, Range and damage are choices, not values of the game.

The [Armor](https://brotato.wiki.spellsandguns.com/Armor) page of the Brotato Wiki gives the damage taken. The seconds between two attacks follow the explanation of mojimoon, listed in the sources of the README. Attack Speed shortens the cooldown, down to 2 frames, and the animation separately. A negative Attack Speed multiplies the cooldown by 1 + its absolute value.

## Lost damage

A hit that exceeds the health left of an enemy loses the difference. The damage per second of a weapon is multiplied by the share that is not lost. This share is the health of the enemies ÷ the damage needed to kill them, critical hits included.

- The enemies are those of each wave of Crash Zone on Danger 5, with their numbers. `enemies.py` lists them with their sources. An enemy counts by its health.
- The share covers the measured wave, the two waves before it and the two after it. On Danger 5, it stops at wave 20.
- Endless repeats the waves 11 to 20: wave 21 has the enemies of wave 11, and wave 30 those of wave 20. Their health follows the Endless factor.
- The additional enemy health of Jack, Curious, Captain, Chef and Diver is included.

With six copies held by Well Rounded, the Hammer loses 72% of its damage around wave 5 and 35% around wave 20. A fast weapon with weak hits, such as SMG, loses less.

Each weapon is supposed to finish its enemies alone, and burns lose nothing. The bosses, the elites, the hordes, the healing of Healer and the health given by Buffer are not counted. Neither is the limit of 100 enemies on the screen.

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

Enemy damage and health multiply the result of every build equally. They change the order of the builds through the lost damage, the healing and the weights below.

### Weight of damage and survival

After wave 20, the health of the enemies grows faster than their damage, and one hit ends up taking all the health of the character. The weight of health, Armor and healing then falls. Damage and Dodge keep a weight of 1.

| Wave | Weight of health, Armor and healing | Damage compared with them |
| --- | --- | --- |
| 20 | 1 | 1 to 1 |
| 30 | 2 ÷ 3 | 1.5 to 1 |
| 40 | 1 ÷ 2 | 2 to 1 |

The formula is 1 ÷ (1 + waves after 20 ÷ 20). The weights are a choice, not a value of the game. Pacifist deals no damage, so its survival keeps its whole weight.

Max HP still counts in the damage of the weapons that use it, such as Excalibur and Potato Thrower. Dodge, Speed and the Range of melee weapons keep a weight of 1.

### Giant Belt and Tardigrade

The value of these two items depends on the enemies. Giant Belt removes a part of the current health of an enemy, and Tardigrade cancels one hit. In Endless, they are judged in three steps:

1. The bans and limits of the game apply. Tardigrade is also left out when the character loses health every second, because each loss breaks one protection, according to its [wiki page](https://brotato.wiki.spellsandguns.com/Tardigrade). The sources are Blood Donation, Bloody Hand, Magma Boots, Scythe and the character Sick.
2. The item must add more to the score than the tier II upgrades of the same base price. An upgrade is worth 37 materials: this is the median of the 73 items that only change stats. Giant Belt costs 110 materials, or 3 upgrades. Tardigrade costs 50 materials, or 1.4 upgrades.
3. The item must pass this test against each of three enemies: Baby Alien (low health), Helmet Alien (strong hits) and Bruiser (high health). Its lowest value then ranks it among the other items.

On Danger 5, the simulated runs judge them like the other items, with the lowest value against the three enemies. In Endless, Tardigrade passes the test for almost every build. The shop targets of these builds always include it, after the key items. A build that loses health every second shows it among the items to avoid. Nothing appears for Bull and Sick, because the game bans the item for them.

The base values come from the [Enemies](https://brotato.wiki.spellsandguns.com/Enemies) page of the wiki. Health and damage are (base + growth × (wave − 1)) × 1.4 for Danger 5, then multiplied by the Endless values above after wave 20. The table gives these values:

| Enemy | Health, base and growth | Damage, base and growth | Health at wave 20 | Damage at wave 20 | Health at wave 40 | Damage at wave 40 |
| --- | --- | --- | --- | --- | --- | --- |
| Baby Alien | 3 + 2 | 1 + 0.6 | 57 | 17 | 1,721 | 249 |
| Helmet Alien | 8 + 4 | 1 + 1 | 118 | 28 | 3,484 | 409 |
| Bruiser | 20 + 11 | 2 + 0.85 | 321 | 25 | 9,539 | 359 |

- Giant Belt: a critical hit also removes 10% of the current health. The gain is the time saved to kill the enemy, and a kill takes at least one attack. The effect is multiplied by 5 ÷ Endless factor, 1 at most. This formula was deduced from the table of the [Giant Belt](https://brotato.wiki.spellsandguns.com/Giant_Belt) page, and gives 79% at wave 40. The 1% against bosses and elites is not counted.
- Tardigrade: the hits that the character can take are health and healing ÷ damage of a hit after Armor, rounded up. Tardigrade adds one hit. Dodge applies apart. Because of the rounding, a small change of health can change the value of the item.

### Items on Danger 5

`simulate.py` plays 100 runs for each build, from wave 1 to wave 20. The items never change the strength or the order of the builds. Each wave has four steps:

1. The stats that grow and Harvesting increase.
2. Each level gives the most useful upgrade. Its size follows the average tier at this level, with the Luck of the character.
3. The shop offers four slots at random. A slot holds an item 65% of the time. The tier of the item follows the wave and Luck.
4. The item with the best gain for its price is bought, as long as the gain is worth more than the price and the materials suffice. The shop is rerolled twice.

A gain counts at two waves: the next hard wave and wave 20.

| Shops | Next hard wave | Weight of this wave | Weight of wave 20 |
| --- | --- | --- | --- |
| 1 to 4 | 5 | 60% | 40% |
| 5 to 8 | 9 | 50% | 50% |
| 9 to 13 | 14 | 35% | 65% |
| 14 to 19 | 20 | 0% | 100% |

The lists of a build come from these runs:

- The key items add the most to the fight: this is the score lost at wave 20 when the item is taken away.
- An item that mostly brings materials or experience is a key item only when it suits the character. The game gives them a common tag, such as Harvesting for Tractor and Farmer, or both depend on the materials kept, such as Piggy Bank and Saver. The gain of Piggy Bank is not measured.
- The other items of this kind can only fill the last places of the shop targets.
- An item with a drawback or a limit that the calculation leaves out is never a key item. It can fill one of the last places of the shop targets. `item_effects.py` gives the reading of each item.
- 30 items have no measure for their main effect, and are never bought in the runs.

The runs add these assumptions:

- Each wave gives (wave + 2)² materials and as much experience. Half of the materials pay the items. The other half pays the weapons and two rerolls in each shop.
- A tier II upgrade is worth an item of 74 materials.
- All the trees are destroyed and everything is picked up. A crate is worth 25% of the price of an item of 37 materials.
- An item is bought three times at most at tier I, twice at tier II and once at tiers III and IV.

### Items in Endless

An item is worth what it adds to the score at wave 40, for its price. Luck and Harvesting count for a quarter of an upgrade.

### Items for structures, in Endless

- Pile of Books: structures use the Crit Chance of the character. Their own Crit Chance is 0% and their critical factor is 2. Sources: [Pile of Books](https://brotato.wiki.spellsandguns.com/Pile_of_Books) page of the wiki and game files.
- Improved Tools: half of the Attack Speed is added to the speed of the structures. At +100% Attack Speed, turrets attack 50% faster. Source: [Improved Tools](https://brotato.wiki.spellsandguns.com/Improved_Tools).
- Clockwork Wasp: +10% speed for the structures.
- Bot-O-Mine: its shots and its mines follow Engineering, % Damage and Crit Chance, at the speed of the structures. Source: [Bot-O-Mine](https://brotato.wiki.spellsandguns.com/Bot-O-Mine).

The first three items are judged with the structures already recommended to the build, one copy of each.

### Items with several effects, in Endless

- An effect that depends on another stat, such as +1% Damage for every 1% Speed, follows the stats of the build.
- A benefit without a figure to compare, such as a longer pickup range, counts for nothing. The item is then worth at least its other effects. It never appears under “Avoid”.
- An item with a harmful effect that the calculation cannot measure, such as stronger enemies, is not judged.
- An item that brings the weapons under their minimum reach is not recommended.
- Esty's Couch is not judged. Its healing grows with the Speed that it removes, and the calculation does not measure the risk of a very low Speed.

### Shop targets

A page shows the items to buy by tier. The wave next to a tier is the first shop where this tier can appear. There is no maximum number of items. Each tier shows its first 12 items, and a button shows the others. The gain for the price chooses these 12 items. A tier shows the key items first, then the others, both in alphabetical order. `shop_targets` in `generate_builds.py` makes the list, and `item_rules.py` holds the rules. The rules are the same for every character. No item is chosen by hand for a character.

The key items, up to eight, are always there, and so are the items that the lists of the build hold. Another item is there when one of these rules calls for it. The tooltip gives the first rule that applies:

1. Weakness or special rule: the text of the item answers an effect of the character. Example: Metal Detector answers -50% materials dropped. The table `NEEDS` links the texts. An effect that the game words in several ways counts the same. Example: Baby Gecko, which attracts materials, answers +33% Map Size like a longer pickup range.
2. Lowered stat: the item raises a stat that the character lowers. Example: Coffee answers -40% Attack Speed.
3. Tag: the item shares a tag with the character. An item with the Structure tag also suits a build that raises Engineering or whose weapons place structures.
4. Price: the gain of the item is worth its price.
5. No drawback: the item takes nothing away, and its gain is worth 25% of its price or more. Example: Boxing Glove.
6. Materials and experience: the item brings some without a drawback, even when the calculation cannot measure how much. Examples: Coupon and Piggy Bank. The tooltip says that an early purchase brings more.
7. Protection: the item blocks shots, draws the enemies away or slows them, without a drawback. Example: Jellyshield. The calculation does not measure this benefit.
8. Stat of the build: the benefit of the item is not measured, the item has no drawback, and one of its tags is a stat that the build raises.
9. Gathering: the item makes the materials easier to collect, without a drawback. Examples: Alien Tongue and Baby Gecko. The calculation gives no value to this benefit. These items come last in their tier, so they never take the place of one of the first 12.
10. Benefit without a measure: the item has no drawback, and its benefit does not depend on a stat, on a kind of weapon or on evolved enemies. Examples: Lumberjack Shirt, Whistle and Anvil. The tooltip says that the benefit is not measured. These items come after all the others in their tier. An item that replaces something is left out, because the exchange can also be a loss. Example: Axolotl.

Rules 1, 2 and 3 accept a measured loss of half a tier II upgrade at most. Rules 1, 3 and 6 to 10 accept a benefit without a measure when the measured drawbacks cost less than two tier II upgrades.

These rules leave an item out:

- The character cannot buy the item, starts with the only copy allowed, or the item is under “Avoid”.
- An effect of the character makes the item useless. Examples: healing items for Golem, and Piggy Bank for Entrepreneur, who loses all materials at the start of waves. The table `USELESS` links the texts.
- The calculation measures a larger loss, or a loss for an item without a link to the character.
- In Endless, the item stops working at wave 20 or only raises Harvesting. Items that hurt the character every second are also left out.

The tooltip adds the condition of a benefit that depends on the way to play, such as “Works on the materials that you keep”. Tardigrade and an item that hurts the character every second can both be there. Their tooltips then say to choose one.

On Danger 5, the first 20 runs measure every item of a tier in one shop: wave 5 for tier I, 10 for tier II, 14 for tier III and 17 for tier IV. In Endless, the gain is what the item adds to the score at wave 40. The first letter of an expansion marks its items, and the expansion filter hides them. An item of an expansion is measured for every character. The game data support this: the list of items that a character never finds names expansion items for characters of the base game, such as Goblet for Golem. An item from another expansion than the one of the character is only compared. It never changes the builds, the key items or the strength, so that these stay valid without the expansion.

`check_builds.py` lists items that players expect for some characters. When one is missing, a rule needs a correction.

## Assumptions of Endless

The calculation of Endless adds these assumptions:

- The strong hit that health must absorb before any healing is multiplied by 1 + factor.
- The enemies of a wave stay as many as on wave 20. The levels then follow the experience of the materials that they drop: level 26 at wave 30 and level 30 at wave 40.
- The value of the items bought follows the materials and the prices: 32 tier II upgrades at wave 30 and 37 at wave 40.
- The items that grow with each wave or each level, such as Vigilante Ring, are bought at wave 20. Their value counts the 20 waves until wave 40.
- Harvesting has no value, because it falls by 20% after each wave from wave 20.
- Creature and Mad Scientist gain no more experience from wave 21, because they lose 5% XP Gain after each wave.
- The shorter pause between two hits, the faster enemies and the additional elites are not counted.

## Assumptions

- The character gains about one level per wave until wave 20. The gain changes with the experience effects of the character.
- A thrust hits two enemies of a group. A sweep or an explosion hits three. A longer reach adds enemies to the hits of melee weapons.
- A third of the projectiles hit when they leave in all directions.
- The score counts twelve seconds of healing.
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
- An enemy hit by a Harpoon Gun held by Diver takes four times the damage for 3 seconds. The first mark is supposed to come after half of the pause between two hits. The lost damage is calculated again with the stronger hits. Builds with one to four Harpoon Guns are compared, because each copy costs 1 material.
- An enemy hit by Ogre for twice its health explodes. One hit is supposed to deal all of this damage, and the explosion is supposed to reach the two other enemies of the group. % Damage and Explosion Damage are supposed to raise the explosion.
- Captain holds five weapons until wave 20, then six in Endless. The free slot gives 60% XP Gain. This plan is stronger than six weapons from the start in both modes. The materials saved on the sixth weapon are not counted.

## Checks

`check_coverage.py` stops the update when an effect of the game has no status. It covers the effects of the characters, the traits of the weapons, Danger 5 and Endless. Each one is counted, assumed or not counted, with a reason written in `coverage.py`. `python3 scripts/check_coverage.py --list` prints them all. With `--wiki`, the script also tells whether the sections of the wiki pages on the modes changed.

`check_builds.py` checks the names, the number of weapons and the order of the builds. `check_model.py` checks negative Armor, the enemies hit by each weapon, the Dodge cap, the Endless factor, the values of the three enemies, the lost damage, the numbers of some enemies, the special effects of Diver, Ogre and Captain, the effect of Giant Belt, the self-damage with Tardigrade, and the items for structures.
