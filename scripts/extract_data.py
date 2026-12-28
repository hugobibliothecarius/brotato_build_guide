"""Build data/game.json from the data templates of the Brotato Wiki (CC BY-SA 4.0).

Usage: python3 scripts/extract_data.py
"""
import json
import re
import string
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

WIKI = "https://brotato.wiki.spellsandguns.com"
OUTPUT = Path(__file__).resolve().parent.parent / "data" / "game.json"
TIERS = ("1", "2", "3", "4")
# The data templates only flag "DLC" content. The DLC page tells which DLC it is.
DLC_PAGE = "Primal Dread DLC"
CORRECTIONS = {"Molotov Cocktai": "Molotov Cocktail"}  # Typing error in the wiki
NOT_ITEMS = {"ban system"}


def api(**params):
    """Call the wiki's MediaWiki API and return the decoded answer."""
    query = urllib.parse.urlencode({"format": "json", "formatversion": 2, **params})
    request = urllib.request.Request(f"{WIKI}/api.php?{query}",
                                     headers={"User-Agent": "Mozilla/5.0 (compatible; generic-client)"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def page(title):
    """Return the source text and revision of a wiki page."""
    answer = api(action="query", prop="revisions", titles=title,
                 rvprop="ids|timestamp|content", rvslots="main")
    revision = answer["query"]["pages"][0]["revisions"][0]
    source = {"page": title, "revision": revision["revid"], "edited": revision["timestamp"][:10],
              "url": f"{WIKI}/index.php?oldid={revision['revid']}"}
    return revision["slots"]["main"]["content"], source


def split_top(text, separator="|"):
    """Split on a separator, except inside {{...}} or [[...]]."""
    parts, depth, start, i = [], 0, 0, 0
    while i < len(text):
        pair = text[i:i + 2]
        if pair in ("{{", "[["):
            depth, i = depth + 1, i + 2
        elif pair in ("}}", "]]"):
            depth, i = depth - 1, i + 2
        else:
            if text[i] == separator and depth == 0:
                parts.append(text[start:i])
                start = i + 1
            i += 1
    parts.append(text[start:])
    return parts


def switch(text):
    """Read a {{#switch:...}} block as a dictionary. Grouped labels share a value."""
    text = text.strip()
    result, labels = {}, []
    for part in split_top(text[2:-2])[1:]:
        name, equals, value = part.partition("=")
        labels.append(name.strip().lower())
        if equals:
            for label in labels:
                if label != "#default":
                    result[label] = value.strip()
            labels = []
    return result


def outer_switch(source):
    """Find the main switch of a data template."""
    parameter = re.compile(r"\{\{\{[^{}]*\}\}\}")
    while parameter.search(source):  # Template parameters, such as {{{1|}}}, hold no data
        source = parameter.sub("", source)
    start = source.index("{{#switch:")
    depth, i = 0, start
    while i < len(source):
        pair = source[i:i + 2]
        if pair == "{{":
            depth, i = depth + 1, i + 2
        elif pair == "}}":
            depth, i = depth - 1, i + 2
            if depth == 0:
                return switch(source[start:i])
        else:
            i += 1
    raise ValueError("Unclosed switch")


def clean(text):
    """Turn wiki markup into plain text."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"\[\[File:[^\]]*\]\]", "", text)
    text = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", text)
    while (found := re.search(r"\{\{([^{}]*)\}\}", text)):
        parts = [p.strip() for p in found.group(1).split("|")]
        name, args = parts[0].lower(), parts[1:]
        plain = [a for a in args if "=" not in a]
        named = dict(a.split("=", 1) for a in args if "=" in a)
        if name == "color":
            value = named.get("text") or (plain[-1] if plain else "")
        elif name == "staticon":
            value = " " + re.sub(r"(?<=[a-z])(?=[A-Z])", " ", plain[0]) + " "
        else:
            value = named.get("name") or (plain[0] if plain else "")
        text = text[:found.start()] + value + text[found.end():]
    text = re.sub(r"<br\s*/?>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text).replace("&nbsp;", " ").replace("'''", "").replace("''", "")
    text = re.sub(r"[ \t]+", " ", text.replace("}", ""))  # Stray brace in one weapon
    text = re.sub(r"\s+([,.)%])", r"\1", text)
    return "\n".join(line.strip() for line in text.split("\n") if line.strip())


def names(text):
    text = clean(text)
    found = [] if text in ("", "-", "None") else [n.strip() for n in text.split(",") if n.strip()]
    return [CORRECTIONS.get(name, name) for name in found]


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower().replace("'", "")).strip("-")


def roman(name):
    """Write a tier number in capitals at the end of a name (Ii becomes II)."""
    return re.sub(r" (I[iv]*)$", lambda m: " " + m[1].upper(), name)


def title_index(titles):
    """Map a lower-case name to the exact page title used by the wiki."""
    return {t.lower().replace("’", "'").replace(":", ""): t for t in titles}


def all_titles():
    titles, extra = [], {}
    while True:
        answer = api(action="query", list="allpages", apnamespace=0, aplimit=500, **extra)
        titles += [p["title"] for p in answer["query"]["allpages"]]
        if "continue" not in answer:
            return titles
        extra = answer["continue"]


def main():
    index = title_index(all_titles())
    sources = []

    def load(title):
        text, source = page(title)
        sources.append(source)
        return outer_switch(text)

    def label(key):
        return index.get(key.replace("’", "'").replace(":", ""), roman(string.capwords(key)))

    text, source = page(DLC_PAGE)
    sources.append(source)
    primal = {n.strip().lower().replace(":", "")
              for n in re.findall(r"\{\{TableRow(?:Character|Item|Weapon)\|([^}]+)\}\}", text)}

    def game_set(key, fields):
        if fields.get("isdlc", "-") in ("-", ""):
            return "base"
        return "primal-dread" if key.replace(":", "") in primal else "abyssal-terrors"

    characters = []
    for key, block in load("Template:Character Data").items():
        f = switch(block)
        characters.append({
            "id": slug(key), "name": label(key), "set": game_set(key, f),
            "effects": clean(f.get("stats", "")).split("\n"),
            "unlockedBy": clean(f.get("unlockedby", "")),
            "tags": names(f.get("wantedtags", "")),
            "startingWeapons": names(f.get("startingwpns", ""))})

    weapons = []
    for key, block in load("Template:Weapon Data").items():
        f = switch(block)
        tiers = {}
        for stat in ("damage", "attackspeed", "crit", "range", "lifesteal", "price"):
            if f.get(stat, "").startswith("{{#switch"):
                values = switch(f[stat])
                for tier in TIERS:
                    value = clean(values.get(tier, "-"))
                    if value not in ("-", ""):
                        tiers.setdefault(tier, {})[stat] = value
        weapons.append({
            "id": slug(key), "name": label(key), "set": game_set(key, f),
            "minTier": clean(f.get("rarity", "")), "classes": names(f.get("types", "")),
            "attack": clean(f.get("attacktype", "")), "special": clean(f.get("special", "")),
            "unlockedBy": clean(f.get("unlockedby", "")),
            "tiers": tiers})

    items = []
    for key, block in load("Template:Item Data").items():
        if key in NOT_ITEMS:
            continue
        f = switch(block)
        items.append({
            "id": slug(key), "name": label(key), "set": game_set(key, f),
            "tier": clean(f.get("rarity", "")), "effects": clean(f.get("stats", "")).split("\n"),
            "price": clean(f.get("price", "")), "limit": clean(f.get("limit", "")),
            "unlockedBy": clean(f.get("unlockedby", "")),
            "tags": names(f.get("tags", ""))})

    text, source = page("Upgrades")
    sources.append(source)
    upgrades = [{"stat": stat.strip(), "tiers": [int(n) for n in values.split("||")]}
                for stat, values in re.findall(
                    r"\[\[([^\]]+)\]\]\s*\n\|\s*(\d+ \|\| \d+ \|\| \d+ \|\| \d+)", text)]

    text, source = page("Template:WeaponClass")
    sources.append(source)
    classes = []
    for key, value in outer_switch(text).items():
        steps = re.findall(r"\((\d)\)\s*([^\n]*)", clean(value))
        if steps:
            classes.append({"id": slug(key), "name": key.title(),
                            "bonuses": {count: bonus for count, bonus in steps}})

    OUTPUT.write_text(json.dumps({
        "retrieved": date.today().isoformat(), "license": "CC BY-SA 4.0", "sources": sources,
        "characters": characters, "weapons": weapons, "classes": classes, "items": items, "upgrades": upgrades,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(characters), "characters,", len(weapons), "weapons,", len(classes), "classes,", len(items), "items,",
          len(upgrades), "upgrades")


if __name__ == "__main__":
    main()
