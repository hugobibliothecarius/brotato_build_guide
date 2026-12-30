"""Check that every effect of the game has a status in the calculation: counted, assumed or not counted.

Usage: python3 scripts/check_coverage.py [path/to/brotato_data.en.json] [--wiki] [--list]

Three groups are checked: the effects of the characters, the traits of the weapons, and the effects of the two modes.
An effect without a status, or a status without an effect, stops the update.
  The simple effects of the characters, such as +10 Max HP, are compared with the numbers of characters.py.
  The other statuses are written in coverage.py, with a reason.
  The weapon traits are read in the source file when its path is given, so that a trait lost by apply_game_data.py still appears.
  --wiki compares the revision of the wiki pages with the one that was read. --list prints every status.
"""
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

from characters import CHARACTERS
from coverage import CHARACTER_EFFECTS, MODES, SHARED_EFFECTS, STATUSES, WEAPON_EFFECTS, WEAPON_FIELDS, WIKI_PAGES

DATA = Path(__file__).resolve().parent.parent / "data" / "game.json"
SOURCE = DATA.parent.parent / "raw_game_files" / "brotato_data.en.json"
WIKI = "https://brotato.wiki.spellsandguns.com/index.php?action=raw&title="


def close(a, b):
    return a is not None and abs(a - b) < 1e-9


def verified(effect, profile):
    """Is this simple effect in the profile of the character, with the same number?"""
    get = lambda part, stat: profile.get(part, {}).get(stat)
    if m := re.fullmatch(r"([+-][\d.]+)% (Items Price|XP Gain|XP required to level up)", effect):
        share = 1 + float(m[1]) / 100
        return (close(profile.get("price"), share) if m[2] == "Items Price" else close(profile.get("xp"), share) if m[2] == "XP Gain"
                else abs(profile.get("xp", 0) * share - 1) < 0.03)
    if m := re.fullmatch(r"\+(\d+)% Enemy health( at the end of a wave)?", effect):
        return close(profile.get("enemy_health", (0, 0))[bool(m[2])], float(m[1]))
    if m := re.fullmatch(r"(.+) modifications are (increased|reduced) by (\d+)%", effect):
        return close(get("gains", "All Damage" if m[1] == "Damage" and get("gains", "Damage") is None else m[1]), float(m[3]) * (1 if m[2] == "increased" else -1))
    if m := re.fullmatch(r"([+-][\d.]+)%? ([A-Z][A-Za-z ]+?) with (\w+) weapons", effect):
        given = profile.get("class_bonus", {}).get(m[3], {})
        return close(given.get("Hit" if m[2] == "Damage" and "%" not in effect else m[2]), float(m[1]))
    if m := re.fullmatch(r"([+-][\d.]+)%? ([A-Z][A-Za-z ]+?) for every (?:permanent )?(\d+)%? ([A-Z][A-Za-z ]+?) you have", effect):
        return (m[2], float(m[1]), m[4], int(m[3])) in [tuple(rule) for rule in profile.get("per", ())]
    if m := re.fullmatch(r"([+-][\d.]+)%? ([A-Z][A-Za-z ]+?) (when you level up|at the end of a wave)", effect):
        return close(get("level" if "level" in m[3] else "wave", m[2]), float(m[1]))
    if m := re.fullmatch(r"You can't equip (melee|ranged) weapons", effect):
        return profile.get("kind") not in (None, m[1])
    if m := re.fullmatch(r"You can equip up to (\d+) weapons at a time", effect):
        return profile.get("weapons") == int(m[1])
    if m := re.fullmatch(r"Dodge is capped at (\d+)%", effect):
        return close(get("caps", "Dodge"), int(m[1]))
    if m := re.fullmatch(r"([+-][\d.]+)%? ([A-Z][A-Za-z ]+?)", effect):
        return close(get("stats", m[2]), float(m[1]))
    return False


def character_statuses(data):
    """Status of each effect: [(character, effect, status, reason)], then the problems."""
    rows, problems, used = [], [], set()
    for character in data["characters"]:
        name, own = character["name"], CHARACTER_EFFECTS.get(character["name"], {})
        for effect in character["effects"]:
            if effect in own:
                used.add((name, effect))
                rows.append((name, effect, *own[effect]))
            elif shared := next((s for pattern, *s in SHARED_EFFECTS if re.fullmatch(pattern, effect)), None):
                rows.append((name, effect, *shared))
            elif verified(effect, CHARACTERS[name]):
                rows.append((name, effect, "counted", "Same number in characters.py"))
            else:
                problems.append(f"{name}: no status for “{effect}”")
        problems += [f"{name}: a status names an effect that the game no longer has, “{e}”" for e in own if (name, e) not in used]
    problems += [f"Status for an unknown character: {n}" for n in CHARACTER_EFFECTS if n not in {c["name"] for c in data["characters"]}]
    return rows, problems


def weapon_statuses(game):
    fields = {f for w in game["weapons"] for f in w["stats"]}
    effects = {e["text_key"] or e["key"] for w in game["weapons"] for e in w["effects"]}
    rows, problems = [], []
    for found, known, what in ((fields, WEAPON_FIELDS, "field"), (effects, WEAPON_EFFECTS, "effect")):
        rows += [(f"weapon {what}", n, *known[n]) for n in sorted(found & set(known))]
        problems += [f"Weapon {what} without a status: {n}" for n in sorted(found - set(known))]
        problems += [f"Status for a weapon {what} that the game no longer has: {n}" for n in sorted(set(known) - found)]
    return rows, problems


def wiki_problems():
    problems = []
    for page, read in WIKI_PAGES.items():
        request = urllib.request.Request(WIKI + urllib.parse.quote(page.replace(" ", "_")), headers={"User-Agent": "Mozilla/5.0"})
        text = urllib.request.urlopen(request, timeout=40).read().decode()
        titles = re.findall(r"^=+ *(.+?) *=+ *$", text, re.M)
        if titles != read:
            problems.append(f"The sections of the wiki page {page} changed: {sorted(set(titles) ^ set(read)) or 'new order'}")
    return problems


def main():
    options, paths = {a for a in sys.argv[1:] if a.startswith("--")}, [Path(a) for a in sys.argv[1:] if not a.startswith("--")]
    rows, problems = character_statuses(json.loads(DATA.read_text(encoding="utf-8")))
    source = paths[0] if paths else SOURCE
    if source.exists():
        more, wrong = weapon_statuses(json.loads(source.read_text(encoding="utf-8")))
        rows, problems = rows + more, problems + wrong
    else:
        print("The traits of the weapons are not checked: give the path of brotato_data.en.json")
    rows += [(mode, effect, *status) for mode, effects in MODES.items() for effect, status in effects.items()]
    if "--wiki" in options:
        problems += wiki_problems()
    problems += [f"{where}, {what}: unknown status {status}, or no reason" for where, what, status, reason in rows if status not in STATUSES or not reason]
    if "--list" in options:
        for row in rows:
            print(" | ".join(row))
    print("\n".join(problems) or "Every effect has a status: " + ", ".join(f"{sum(r[2] == s for r in rows)} {s}" for s in STATUSES))
    sys.exit(bool(problems))


if __name__ == "__main__":
    main()
