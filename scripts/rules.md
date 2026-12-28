# Calculation rules

The builds come from a calculation on the game statistics. They have not been tested in the game. The constants are at the top of `generate_builds.py`, and the effects of each character are in `characters.py`.

## Method

No build is copied from another guide. The calculation has four steps:

1. The effects of the character become numbers, in `characters.py`.
2. Weapons are compared by their damage per second, on one enemy and on a group of three.
3. The most useful tier II upgrade is added, one at a time, up to wave 20.
4. Items are compared by everything they add and remove, for their price.

The score of a build multiplies its damage by its survival. It is measured at waves 5, 14 and 20, with tier I, III and IV weapons. The page shows the strength of each build in percent of the strongest one, overall and at each of these waves. At a wave, a build is strong from 90% of the best build of the character, average from 75% and weak below.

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

Dodge stops at 60%. The cap is 90% for Ghost, 70% for Cryptid and 20% for Sailor. Life Steal heals 10 HP per second at most. No upgrade is spent above a cap.

## Assumptions


- The character gains about one level per wave. The gain changes with the experience effects of the character.
- A thrust hits two enemies of a group. A sweep or an explosion hits three.
- A third of the projectiles hit when they leave in all directions.
- The score counts ten seconds of healing.
- “Damage modifications” cover % Damage, Melee Damage, Ranged Damage and Elemental Damage.
- A projectile bounces first, then pierces, and stops after three enemies. Each step loses the share of damage that the game gives to the weapon. An explosion counts once per projectile.
- From wave 14, Ricochet, Bandana or Sharp Bullet can replace three tier II upgrades, once each, for builds with ranged weapons. The pets of Beast Master follow the same rule.
- The other items with special effects are not compared, except turrets, traps and mines. Cyberball, Rip and Tear and Spicy Sauce depend on the enemies killed or the consumables picked up, which the calculation does not know. Knockback is not counted.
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

`check_builds.py` checks the names, the number of weapons and the order of the builds. `check_model.py` checks negative Armor, the enemies hit by each weapon and the Dodge cap.
