"""Copie le plugin Lycoris dans le coffre Obsidian (la racine du dépôt par défaut).

Ne copie que les trois fichiers du plugin et n'active rien : l'activation se fait dans Obsidian.
Usage : python scripts/install_obsidian_plugin.py [chemin du coffre]
"""

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "obsidian-plugin" / "lycoris-graph"
FILES = ("manifest.json", "main.js", "styles.css")


def main(arguments: list[str]) -> int:
    vault = Path(arguments[0]).resolve() if arguments else ROOT
    if not (vault / ".obsidian").is_dir():
        print(f"Pas un coffre Obsidian (dossier .obsidian absent) : {vault}", file=sys.stderr)
        return 1

    target = vault / ".obsidian" / "plugins" / SOURCE.name
    target.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        shutil.copyfile(SOURCE / name, target / name)
    print(f"Plugin copié dans {target}")
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
