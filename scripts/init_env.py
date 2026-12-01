"""Crée ou complète .env à partir de .env.example avec des secrets aléatoires.

- .env absent : il est créé.
- .env présent : seules les variables manquantes sont ajoutées ; les lignes existantes ne changent jamais.
Aucun secret n'est affiché.
Usage : python3 scripts/init_env.py  (bibliothèque standard uniquement)
"""

import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLACEHOLDER = "CHANGE_ME"


def parse(lines: list[str]) -> dict[str, str]:
    values = {}
    for line in lines:
        name, separator, value = line.partition("=")
        if separator and not line.lstrip().startswith("#"):
            values[name.strip()] = value
    return values


def main() -> int:
    template = (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
    target = ROOT / ".env"

    if not target.exists():
        lines = [
            f"{line.partition('=')[0]}={secrets.token_urlsafe(24)}"
            if line.partition("=")[2] == PLACEHOLDER and not line.startswith("#")
            else line
            for line in template
        ]
        with open(target, "x", encoding="utf-8", newline="\n") as env_file:
            env_file.write("\n".join(lines) + "\n")
        target.chmod(0o600)
        print(".env créé (secrets non affichés).")
        return 0

    existing = parse(target.read_text(encoding="utf-8").splitlines())
    added = []
    for name, value in parse(template).items():
        if name not in existing:
            added.append(f"{name}={secrets.token_urlsafe(24) if value == PLACEHOLDER else value}")
    if not added:
        print(".env est déjà complet : rien n'a été modifié.")
        return 0

    with open(target, "a", encoding="utf-8", newline="\n") as env_file:
        if target.stat().st_size and not target.read_text(encoding="utf-8").endswith("\n"):
            env_file.write("\n")
        env_file.write("\n".join(added) + "\n")
    print(f"{len(added)} variable(s) ajoutée(s) à .env (valeurs non affichées).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
