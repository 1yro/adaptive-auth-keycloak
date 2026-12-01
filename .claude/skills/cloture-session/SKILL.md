---
name: cloture-session
description: Clôturer une session de travail significative sur le projet - mettre à jour PROJECT_STATE, le journal, les fonctionnalités, les décisions et les apprentissages, puis vérifier la documentation.
---

# Clôture de session

Ne documenter que ce qui sert la suite du projet.

1. `git status --short` et `git diff --stat` pour lister ce qui a réellement changé.
2. `docs/PROJECT_STATE.md` : objectif, fonctionnalités, problèmes connus, prochaine action (une seule, concrète).
3. `docs/03-DEVELOPPEMENT/Fonctionnalités.md` : états, avec la preuve pour « Testée ».
4. `docs/09-AVANCEMENT/Journal.md` : une entrée datée de 5 à 10 lignes (fait, vérifié, non vérifié).
5. Si nécessaire : décision dans `docs/06-DECISIONS/`, erreur résolue ou commande validée dans `docs/07-APPRENTISSAGES/`, source dans `docs/08-RECHERCHE/Références.md`.
6. Corriger une contradiction seulement après vérification.
7. `python scripts/check_docs.py` doit réussir.
8. Ne pas committer sans demande de l'étudiant ; vérifier qu'aucun secret n'est ajouté.
