# Authentification adaptative avec Keycloak

Projet de Master en cybersécurité : adapter les contrôles de connexion au niveau de risque estimé, puis évaluer le résultat.

**État actuel :** Keycloak, PostgreSQL, realm de développement et moteur de risque Python, **reliés** : après le mot de passe, le niveau de risque décide des contrôles (faible : mot de passe seul ; modéré ou élevé : second facteur ; critique : refus). L'application web de démonstration et les simulations d'évaluation ne sont pas écrites. Voir [PROJECT_STATE](docs/PROJECT_STATE.md).

## Prérequis

- Docker Engine avec Compose v2 ou plus récent (testé : Engine 29.10.1, Compose 5.8.1, Ubuntu 26.04 sous WSL 2).
- Python 3 pour les secrets et les tests ; `curl` et `git` pour le test de fumée.
- Environ 1,5 Go de mémoire disponible pour les conteneurs, davantage recommandé.
- Accès à Internet au premier `docker compose up` : images (Keycloak 750 Mo, PostgreSQL 667 Mo, Maven 814 Mo, Python 176 Mo) et dépendances Maven et Python. Aucun JDK ni Maven n'est requis sur la machine.

Sous Windows, les commandes suivantes s'exécutent dans un terminal Ubuntu (WSL), à la racine du dépôt. Installation de Docker dans WSL : `bash scripts/install-docker-wsl.sh` (à relire avant de le lancer).

## Démarrage

```bash
python3 scripts/init_env.py        # crée .env avec des secrets aléatoires (une seule fois)
docker compose up -d --build --wait  # construit l'image Keycloak, démarre et attend la bonne santé
bash scripts/smoke_test.sh         # vérifie l'environnement
```

- Console d'administration : http://localhost:8080/admin/ (identifiants dans `.env`).
- Keycloak crée un administrateur **temporaire** au premier démarrage.

Sous WSL, la distribution peut s'arrêter quand aucun terminal Ubuntu n'est ouvert, et la pile avec elle : en garder un ouvert pendant l'utilisation.

## Realm de développement et flux adaptatif

Au premier démarrage, le realm `adaptive` est importé (comptes synthétiques `alice` avec TOTP, `bob` et `carol` sans second facteur, client `demo-app` ; mots de passe dans `.env`). Le flux de connexion adaptatif et le client `adaptive-lab` se créent ensuite :

```bash
python3 keycloak/provision_flows.py
```

Réimporter le realm après modification de `keycloak/realm/adaptive-realm.json` (détruit les comptes et sessions de ce realm) :

```bash
python3 scripts/reset_realm.py --yes && docker compose restart keycloak && python3 keycloak/provision_flows.py
```

## Tests de bout en bout

```bash
python3 tests/e2e/test_oidc.py -v           # flux Authorization Code + PKCE et protections
python3 tests/e2e/test_adaptive_flow.py -v  # niveaux de risque du prototype
python3 tests/e2e/test_accounts_sessions.py -v  # mots de passe, expirations, sessions, enrôlement TOTP, cookies
python3 tests/e2e/test_risk_integration.py -v   # Keycloak décide avec le vrai moteur (niveaux, pannes, adresses)
```

Le fichier `.env` active le **profil de laboratoire** (`COMPOSE_FILE=docker-compose.yml:docker-compose.lab.yml`) : Keycloak croit alors `X-Forwarded-For` quand il vient de la passerelle Docker, ce qui permet de simuler l'adresse d'un client avec les plages privées 10.10/16 (« France »), 10.20/16 (« États-Unis »), 10.30/16 (« Japon », moitié haute listée comme abusive). Ne jamais l'utiliser en dehors d'un poste de développement. Après avoir changé ce profil ou le sous-réseau : `docker compose up -d --force-recreate`.

Les tests utilisent des codes TOTP à usage unique : enchaînés, ils attendent parfois la fenêtre de 30 secondes suivante.

## Simulation et évaluation

`simulator/` génère des jeux synthétiques **étiquetés** et reproductibles (légitimes : habituel, nouvel appareil, nouvelle adresse, voyage, VPN, nuit ; attaques : force brute, credential stuffing, mot de passe volé, contexte imité, cookie volé), puis les rejoue selon quatre configurations (C0 mot de passe seul, C1 avec détection de force brute, C2 second facteur systématique, C3 adaptatif) avec le vrai cœur du moteur. Python standard, sans Docker.

```bash
python -m simulator.run --seed 0 --out simulator/out/dev0 --report   # jeu, rejeu, tableau de mesures
python -m unittest discover -s simulator/tests -t .                   # tests du simulateur
```

Les graines de calibration et d'évaluation sont dans `simulator/seeds.json` ; voir `docs/05-TESTS/Scénarios et jeux de données.md` pour les hypothèses et les limites.

## Moteur de risque

Service Python (`risk-engine/`) qui calcule un niveau de risque explicable (faible, modéré, élevé, critique) à partir de neuf signaux pondérés. Le score est une heuristique, pas une probabilité. Il n'est pas publié sur l'hôte et exige un jeton de service. Poids et seuils : `risk-engine/policy/default.json` (hypothèses de départ).

```bash
python3 -m unittest discover -s risk-engine/tests -t risk-engine                       # cœur, sans installation
docker compose exec -T risk-engine python -m unittest discover -s integration -t . -v  # API et base
```

La géolocalisation et la réputation d'adresses sont des tables **synthétiques** de laboratoire : le moteur n'interroge aucun service externe.

## Arrêt et réinitialisation

```bash
docker compose down                # arrête ; les données sont conservées
```

`docker compose down -v` **détruit la base de données**. C'est nécessaire si les mots de passe de `.env` changent, car ils ne sont appliqués qu'à la création du volume.

Un volume créé par l'ancienne version du Compose (PostgreSQL avec l'utilisateur `keycloak`) porte un autre nom de projet et n'est pas réutilisé.

## Sécurité

- Environnement **local de développement** : `start-dev`, HTTP, port lié à `127.0.0.1`. Ne pas l'exposer.
- Aucun secret dans Git. Les anciens mots de passe présents dans l'historique ne doivent plus être utilisés.
- Simulations d'attaque uniquement contre cette pile, avec des données synthétiques.

## Visualisation Obsidian (facultatif)

Le plugin Lycoris dessine les notes et leurs liens en forme de fleur : `python scripts/install_obsidian_plugin.py`, puis activation dans Obsidian. Détails dans `docs/03-DEVELOPPEMENT/Visualisation Lycoris.md`.

## Structure

| Chemin | Contenu |
|---|---|
| `docker-compose.yml`, `.env.example` | Services et configuration |
| `docker-compose.lab.yml` | Profil de laboratoire : adresses sources simulables |
| `postgres/init/` | Création des bases `keycloak` et `risk` |
| `keycloak/` | Image avec extensions Java (`extensions/adaptive-spi`), realm importé, provisionnement du flux |
| `risk-engine/` | Moteur de risque : cœur, API, migrations, politique, tests |
| `simulator/` | Jeux de données synthétiques, rejeu des configurations, mesures |
| `tests/e2e/` | Tests de bout en bout OIDC et flux adaptatif |
| `scripts/` | Secrets, tests, vérification de la documentation |
| `obsidian-plugin/` | Plugin Lycoris et ses tests |
| `docs/` | Mémoire du projet (coffre Obsidian), voir [Index](docs/00-INDEX/Index.md) |
