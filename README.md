# Authentification adaptative avec Keycloak

Projet de Master en cybersécurité : adapter les contrôles de connexion au niveau de risque estimé, puis évaluer le résultat.

**État actuel :** environnement de développement (Keycloak + PostgreSQL). Le moteur de risque, les extensions Keycloak et l'application de démonstration ne sont pas encore écrits. Voir [PROJECT_STATE](docs/PROJECT_STATE.md).

## Prérequis

- Docker Engine avec Compose v2 ou plus récent (testé : Engine 29.10.1, Compose 5.8.1, Ubuntu 26.04 sous WSL 2).
- Python 3 pour générer les secrets.
- `curl` et `git` pour le test.
- Environ 1 Go de mémoire disponible pour les conteneurs, davantage recommandé.

Sous Windows, les commandes suivantes s'exécutent dans un terminal Ubuntu (WSL), à la racine du dépôt. Installation de Docker dans WSL : `bash scripts/install-docker-wsl.sh` (à relire avant de le lancer).

## Démarrage

```bash
python3 scripts/init_env.py        # crée .env avec des secrets aléatoires (une seule fois)
docker compose up -d --wait        # démarre et attend que les services soient sains
bash scripts/smoke_test.sh         # vérifie l'environnement
```

- Console d'administration : http://localhost:8080/admin/ (identifiants dans `.env`).
- Keycloak crée un administrateur **temporaire** au premier démarrage.

Sous WSL, la distribution peut s'arrêter quand aucun terminal Ubuntu n'est ouvert, et la pile avec elle : en garder un ouvert pendant l'utilisation.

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
| `postgres/init/` | Création des bases `keycloak` et `risk` |
| `scripts/` | Secrets, tests, vérification de la documentation |
| `obsidian-plugin/` | Plugin Lycoris et ses tests |
| `docs/` | Mémoire du projet (coffre Obsidian), voir [Index](docs/00-INDEX/Index.md) |
