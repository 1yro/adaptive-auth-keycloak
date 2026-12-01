---
paths:
  - "docs/**/*.md"
---

# Règles de la mémoire Obsidian

- Une note = un sujet ; relier avec `[[Nom de note]]` (noms de fichiers uniques).
- Mettre à jour la note existante plutôt que d'en créer une nouvelle.
- Faits techniques : source et date de vérification. Sinon écrire « à vérifier ».
- États des fonctionnalités : À étudier, À développer, En cours, Implémentée, Testée, Validée.
  « Testée » exige un test exécuté et référencé ; « Validée » exige l'accord de l'étudiant.
- Décisions : `06-DECISIONS/ADR-NNN ...` avec statut Proposée, Acceptée, Remplacée ou Rejetée.
- Résultats : seulement des mesures réelles, avec commit, configuration, graine et commande.
- Contenu périmé : déplacer vers `10-ARCHIVES/`, ne pas supprimer.
- `PROJECT_STATE.md` reste court (moins de 80 lignes) : il est chargé à chaque session.
- Terminer par `python scripts/check_docs.py`.
