"""Write the version of the files in index.html, so that a browser never mixes a new page with old files.

Usage: python3 scripts/set_version.py           after any change to css, js, data or assets
       python3 scripts/set_version.py --check   only say if the version is out of date

GitHub Pages lets browsers keep each file for ten minutes. The version comes from the content of the files:
when one of them changes, their addresses change too, and the browser asks for them again.
"""
import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = ("css/style.css", "js/app.js", "data/builds.json", "data/builds_endless.json", "data/game.json",
         "assets/icons/icons.json", "assets/icons/icons.webp")
ADDRESS = re.compile(r'(?<=")(css/style\.css|js/app\.js)(\?v=\w*)?(?=")')


def version():
    content = hashlib.sha256()
    for file in FILES:
        path = ROOT / file
        content.update(hashlib.sha256(path.read_bytes() if path.exists() else b"").digest())
    return content.hexdigest()[:10]


def main():
    page = ROOT / "index.html"
    old = page.read_text(encoding="utf-8")
    new, count = ADDRESS.subn(lambda found: f"{found[1]}?v={version()}", old)
    if count != 2:
        raise SystemExit("index.html: the addresses of css/style.css and js/app.js were not found")
    if "--check" in sys.argv:
        raise SystemExit("index.html: old version, run python3 scripts/set_version.py" if new != old else 0)
    page.write_text(new, encoding="utf-8")
    print(f"Version {version()}")


if __name__ == "__main__":
    main()
