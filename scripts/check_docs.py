"""Vérifie la mémoire du projet : liens Obsidian, noms uniques, états et PROJECT_STATE.

Usage : python scripts/check_docs.py  (bibliothèque standard uniquement)
"""

import re
import sys
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"
STATES = {"À étudier", "À développer", "En cours", "Implémentée", "Testée", "Validée"}
STATE_SECTIONS = (
    "Objectif actuel",
    "Architecture retenue",
    "Technologies",
    "Fonctionnalités terminées",
    "Fonctionnalités en cours",
    "Problèmes connus",
    "Décisions importantes",
    "Prochaine action concrète",
)
MAX_STATE_LINES = 80


def prose(text: str) -> str:
    """Retire les blocs et fragments de code, où `[[x]]` n'est pas un lien."""
    return re.sub(r"```.*?```|`[^`\n]*`", "", text, flags=re.DOTALL)


def main() -> int:
    notes = [p for p in DOCS.rglob("*.md") if ".obsidian" not in p.parts]
    errors = []

    by_name: dict[str, Path] = {}
    for note in notes:
        key = note.stem.casefold()
        if key in by_name:
            errors.append(f"nom en double : {note.name}")
        by_name[key] = note

    links = 0
    for note in notes:
        for target in re.findall(r"\[\[([^\]|#]+)", prose(note.read_text(encoding="utf-8"))):
            links += 1
            if target.strip().casefold() not in by_name:
                errors.append(f"{note.relative_to(DOCS)} : lien cassé [[{target}]]")

    state_file = DOCS / "PROJECT_STATE.md"
    state = state_file.read_text(encoding="utf-8")
    for section in STATE_SECTIONS:
        if not re.search(rf"^## {re.escape(section)}", state, flags=re.MULTILINE):
            errors.append(f"PROJECT_STATE : section absente « {section} »")
    if len(state.splitlines()) > MAX_STATE_LINES:
        errors.append(f"PROJECT_STATE : plus de {MAX_STATE_LINES} lignes")

    features = 0
    table = DOCS / "03-DEVELOPPEMENT" / "Fonctionnalités.md"
    for line in table.read_text(encoding="utf-8").splitlines():
        if not line.startswith("| F-"):
            continue
        features += 1
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) != 6 or cells[4] not in STATES:
            errors.append(f"fonctionnalité mal formée ou état inconnu : {cells[0]}")
        elif cells[4] in {"Testée", "Validée"} and cells[5] in {"", "—"}:
            errors.append(f"{cells[0]} : « {cells[4]} » sans preuve de test")

    for error in errors:
        print(f"ERREUR  {error}")
    print(f"{len(notes)} notes, {links} liens, {features} fonctionnalités, {len(errors)} erreur(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
