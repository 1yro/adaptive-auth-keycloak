"""Crée .env à partir de .env.example avec des secrets aléatoires.

Ne remplace jamais un .env existant et n'affiche aucun secret.
Usage : python3 scripts/init_env.py  (bibliothèque standard uniquement)
"""

import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLACEHOLDER = "CHANGE_ME"


def main() -> int:
    lines = (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
    for index, line in enumerate(lines):
        name, separator, value = line.partition("=")
        if separator and value == PLACEHOLDER and not name.startswith("#"):
            lines[index] = f"{name}={secrets.token_urlsafe(24)}"

    try:
        with open(ROOT / ".env", "x", encoding="utf-8", newline="\n") as env_file:
            env_file.write("\n".join(lines) + "\n")
    except FileExistsError:
        print(".env existe déjà : rien n'a été modifié.", file=sys.stderr)
        return 1

    (ROOT / ".env").chmod(0o600)
    print(".env créé (secrets non affichés).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
