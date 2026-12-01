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
- Tester l'environnement : `wsl -d Ubuntu -- bash scripts/smoke_test.sh < /dev/null` (sans la redirection, il consomme l'entrée standard)
- Tests de bout en bout (dans WSL, pile démarrée) : `python3 tests/e2e/test_oidc.py`, `test_adaptive_flow.py`, `test_accounts_sessions.py` (modifie temporairement des réglages du realm et les restaure) et `test_risk_integration.py` (arrête et fige le moteur pendant les essais de panne). Chaque suite fixe l'état dont elle a besoin ; une adresse neuve par test.
- Le profil de laboratoire (`COMPOSE_FILE` dans `.env`) permet de simuler l'adresse source par `X-Forwarded-For` avec des plages privées 10.10/16, 10.20/16, 10.30/16 ; une adresse publique ferait exiger HTTPS.
- Simulateur : `python -m unittest discover -s simulator/tests -t .` ; jeu et rejeu : `python -m simulator.run --seed N --out DOSSIER --report`. Ne jamais régler la politique sur les graines d'évaluation (`simulator/seeds.json`) : calibration 101 à 103 seulement. Campagne (déjà exécutée, résultats figés dans `simulator/results/phase10/`) : `python -m simulator.calibrate`, `python -m simulator.evaluate --out DOSSIER` ; rejeu par l'API réelle : `bash scripts/live_replay.sh DOSSIER_DU_JEU [SORTIE] [POLITIQUE_DANS_LE_CONTENEUR]` (dans WSL) ; temps de connexion : `python3 tests/e2e/measure_latency.py --out FICHIER`.
- Démonstration commentée (WSL, pile démarrée) : `python3 scripts/demo.py --pause` ; voir `docs/05-TESTS/Démonstration.md`.
- Moteur de risque : `python -m unittest discover -s risk-engine/tests -t risk-engine` (hôte) ; API et base : `docker compose exec -T risk-engine python -m unittest discover -s integration -t . -v`. Copier un fichier dans ce conteneur (lecture seule) : `docker compose exec -T risk-engine sh -c 'cat > /tmp/f' < fichier`.
- WSL s'arrête sans processus ouvert : lancer `wsl -d Ubuntu -- sleep 7200` en arrière-plan pendant une session de travail.
- Réimporter le realm : voir README (détruit les comptes du realm de développement : demander).
- `docker compose config` sans `--quiet` affiche les secrets : toujours ajouter `--quiet`.
- `docker compose down -v` détruit les données : demander avant.

## Fin de session significative

Utiliser le skill `cloture-session`.
