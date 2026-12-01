# Journal

## 2026-12-01 — Première mission

- Fait : audit machine, dépôt et coffre ; architecture, comparaisons, menaces, protocole, plan ; mémoire `docs/` et instructions Claude Code.
- Vérifié : versions et API sur sources officielles ; liens et structure par `scripts/check_docs.py`.
- Non vérifié : aucun composant exécuté (Docker absent).
- Suite : voir [[PROJECT_STATE]].

## 2026-12-01 — Validation et préparation de la phase 4

- Fait : ADR-001 à 005 acceptés par l'étudiant ; script d'installation de Docker écrit d'après la procédure officielle.
- Vérifié : syntaxe du script et détection des paquets incompatibles (lecture seule) ; documentation.
- Non vérifié : installation elle-même.

## 2026-12-01 — Phase 4 : environnement

- Fait : Docker installé par l'étudiant ; Compose réécrit, secrets générés, deux bases, README, test de fumée.
- Vérifié : 13 contrôles réussis, aussi après `down` puis `up` ; le test échoue bien si Keycloak est arrêté ; Compose refuse de démarrer sans variables.
- Non vérifié : clone neuf, autre machine, tenue en charge.

## 2026-12-01 — Visualisation Lycoris

- Fait : plugin, tests, script d'installation, copie dans le coffre.
- Vérifié : 17 tests ; contrôle négatif détecté ; banc d'essai navigateur ; un bug de redessin reproduit puis corrigé.
- Correction : l'affichage d'abord noté comme confirmé ne venait pas du plugin, qui n'était pas activé.
- Puis : module activé par l'étudiant ; rendu et survol vus dans Obsidian, comptes conformes (30 notes, 70 liens).
- Non vérifié dans Obsidian : clic, zoom, filtres, formation, mise à jour automatique.
