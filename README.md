# Brotato Build Guide

An unofficial guide to character builds in Brotato, a game developed by Blobfish Games. It covers the base game and the Abyssal Terrors and Primal Dread expansions. It is designed for a phone next to the console, and also works on a computer.

The guide is available at [hugobernier.info/brotato_build_guide](https://hugobernier.info/brotato_build_guide/).

## Features

- A grid of the 74 characters, with a search by name and filters by expansion
- Favorites, chosen with the star of a character and shown first in the grid
- Two modes: Danger 5 and Endless
- Two or three builds for each character and each mode, in tabs, from the strongest to the weakest
- Weapons and class bonuses, stats to raise with the value of each upgrade tier, and strength at three waves
- Shop targets: every useful item to buy, by tier, the key items first, with the reason in a tooltip, and three items to avoid
- A search among all the items of the shop, which tells whether the open build wants the item found
- A plan by waves, the origin of each stat and the technical notes, under “Details”
- Colors that always come with a sign and a word
- An address for each character and each build, such as `#crazy`, `#crazy--six-claws` and `#endless/crazy`

The browser keeps the expansion filters, the favorites and the last characters opened between visits. This information stays in the browser.

## Method

The builds are calculated from the game statistics, at waves 5, 14 and 20 for Danger 5 and at waves 20, 30 and 40 for Endless. No build is copied from another guide. The builds have not been tested in the game.

The formulas, the thresholds and the special rules are in [scripts/rules.md](scripts/rules.md).

## Files

| File | Content |
| --- | --- |
| `index.html` | Page structure |
| `css/style.css` | Style |
| `js/app.js` | Display, filters and addresses |
| `assets/` | Logo, font with its license, and reduced icons of the game |
| `data/builds.json` | Danger 5 builds, game version and thresholds, written by `scripts/generate_builds.py` |
| `data/builds_endless.json` | Endless builds, in the same format |
| `data/game.json` | Characters, weapons, items and upgrades, for the tooltips and the calculation |
| `scripts/` | Python scripts that prepare the data and the builds |
| `AI-DECLARATION.md` | Generative AI use statement |

## Data update

The scripts need Python 3.11 or later. Only the icons need another package, listed in `scripts/requirements.txt`. After a game update:

1. Put `brotato_data.en.json` in the folder `raw_game_files`, which Git ignores. This file comes from the `public/data` folder of the GitHub repository mojimoon/brotato.
2. Update the data, the builds and the checks: `python3 scripts/update.py`
3. Send the changed files to GitHub, `index.html` included.

The addresses in `index.html` contain a version, so that browsers never mix a new page with old files. After a change to `css`, `js`, `data` or `assets` without `update.py`, run `python3 scripts/set_version.py`.

When both sources differ, the game statistics replace the wiki. To update the icons, put the Blobfish Games press kit in `raw_game_files/press_kit` before step 2. Images from the wiki go in its `wiki` subfolder.

## Local preview

The page loads its data files, so it needs a web server. In the project folder, run `python3 -m http.server`, then open `http://localhost:8000`.

## License and intellectual property

`data/game.json` adapts content from the Brotato Wiki. Like the wiki, it is released under the [Creative Commons Attribution-ShareAlike 4.0 International License](https://creativecommons.org/licenses/by-sa/4.0/) (CC BY-SA 4.0). The Lilita One font is released under the SIL Open Font License 1.1. The rest of the project is released under the [MIT License](LICENSE).

Brotato is a game developed by Blobfish Games. Its name, characters and images belong to their respective owners. The licenses above do not cover the icons in `assets/icons/`. The icons come from the Blobfish Games press kit, reduced to the size of the page. The icons of Chimera Cells and Evolved Leap are not in the press kit and come from the Brotato Wiki. All the icons only identify the characters, weapons and items. The original images are not in this repository. The page also works without the icons.

This guide is free and has no advertising. It is not affiliated with Blobfish Games.

## Sources

- [mojimoon, “brotato”](https://github.com/mojimoon/brotato): statistics extracted from the game
- [mojimoon, “Detailed Explanation of Brotato’s Weapon Cooldown Mechanics”](https://github.com/mojimoon/brotato/blob/main/docs/Brotato-weapon-cooldown-en.md): time between two attacks
- [Blobfish Games, “Brotato” press kit](https://blobfishgames.notion.site/Brotato-cb88a14520ba4703ae9aed4ab438427c): icons
- [Brotato Wiki](https://brotato.wiki.spellsandguns.com/): unlock conditions, attack types, item tags, stat rules, health of the enemies and two icons
- [teemo.dev, “Brotato waves”](https://teemo.dev/game-design/brotato/wiki/waves/): enemies of each wave
