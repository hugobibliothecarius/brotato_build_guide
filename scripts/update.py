"""Update everything after a new version of the game, one step after the other. Stop at the first failure.

Usage: python3 scripts/update.py

The folder raw_game_files holds the source files. Git ignores it:
  brotato_data.en.json   statistics extracted from the game
  press_kit              Blobfish Games press kit, needed only when the icons change
"""
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
RAW = SCRIPTS.parent / "raw_game_files"


def main():
    statistics, press_kit = RAW / "brotato_data.en.json", RAW / "press_kit"
    if not statistics.exists():
        raise SystemExit("raw_game_files/brotato_data.en.json is missing")
    steps = [("extract_data.py",), ("apply_game_data.py", statistics), ("check_coverage.py", statistics), ("generate_builds.py",)]
    if press_kit.exists():
        steps.append(("make_icons.py", press_kit))
    steps += [("check_builds.py",), ("check_model.py",), ("set_version.py",)]
    for script, *arguments in steps:
        print(f"\n{script}", flush=True)
        if subprocess.run([sys.executable, SCRIPTS / script, *arguments]).returncode:
            raise SystemExit(f"{script} failed: the next steps did not run")


if __name__ == "__main__":
    main()
