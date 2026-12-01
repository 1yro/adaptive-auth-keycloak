# Authentification adaptative — instructions de projet

Projet de Master en cybersécurité : conception et évaluation d'un système d'authentification adaptative (Keycloak, OIDC/OAuth 2.0, moteur de risque, PostgreSQL, Docker). Langue de travail et de documentation : français.

L'état courant est importé ci-dessous ; il suffit à démarrer une tâche.

@docs/PROJECT_STATE.md

## Récupération du contexte

1. Partir de l'état ci-dessus et de la demande.
2. Ouvrir seulement les notes utiles, via `docs/00-INDEX/Index.md`.
3. Chercher (Grep) avant de lire ; ne pas relire un fichier déjà connu.
4. Avant d'analyser ou de rechercher en ligne, vérifier `docs/06-DECISIONS/`, `docs/07-APPRENTISSAGES/` et `docs/08-RECHERCHE/`.

## Règles absolues

- Ne jamais annoncer un test ou un résultat sans exécution réelle. Distinguer **mesuré**, **hypothèse** et **attendu**.
- Une décision n'est « Acceptée » qu'après accord explicite de l'étudiant ; sinon « Proposée ».
- Aucun secret dans Git ni dans les notes ; configuration par variables d'environnement (`.env`, non versionné). Ne pas afficher le contenu de `.env`.
- Simulations offensives uniquement contre la pile locale de ce dépôt, avec des comptes et données synthétiques.
- Ne pas supprimer de données (volumes Docker compris) ni modifier la machine sans autorisation.
- Versions et API : vérifier dans la documentation officielle avant de s'y fier, noter la source et la date.
- Un score de risque est une heuristique, jamais une probabilité.
- Code simple, testé, maintenable ; pas de dépendance sans besoin identifié.
- Changer de technologie exige une note de décision.

## Pédagogie

Expliquer brièvement les concepts nouveaux et la raison des choix : l'étudiant doit pouvoir les défendre devant un jury.

## Commandes

- Vérifier la documentation : `python scripts/check_docs.py`
- Tester le plugin Obsidian : `node --test obsidian-plugin/lycoris-graph/test/core.test.js` ; l'installer : `python scripts/install_obsidian_plugin.py`
- Docker n'est disponible que dans WSL. Depuis PowerShell, à la racine : `wsl -d Ubuntu -- docker compose up -d --wait`
- Tester l'environnement : `wsl -d Ubuntu -- bash scripts/smoke_test.sh`
- `docker compose config` sans `--quiet` affiche les secrets : toujours ajouter `--quiet`.
- `docker compose down -v` détruit les données : demander avant.

## Fin de session significative

Utiliser le skill `cloture-session`.
