# Docker et PostgreSQL

## Installation sur la machine de développement (à faire par l'étudiant)

| Option | Pour | Contre |
|---|---|---|
| **Docker Engine dans WSL Ubuntu 26.04** (recommandé) | Version listée comme prise en charge, plus léger | Installation en ligne de commande avec `sudo` |
| Docker Desktop | Interface graphique ; gratuit pour l'éducation | 8 Go de RAM demandés, machine à 7,7 Go |

- Guide Engine : https://docs.docker.com/engine/install/ubuntu/ (paquets `docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin`).
- **Installé** le 2026-12-01 avec `scripts/install-docker-wsl.sh` : Engine 29.10.1, Compose 5.8.1, service activé, utilisateur dans le groupe `docker`.
- Pour utiliser `docker` sans `sudo` : `sudo usermod -aG docker $USER` dans Ubuntu, puis redémarrer la distribution. Ce groupe donne des privilèges équivalents à root (https://docs.docker.com/engine/install/linux-postinstall/).
- Les ports publiés par Docker contournent les règles `ufw` : lier à `127.0.0.1`.
- Les pages Docker consultées ne traitent pas de WSL.
- WSL utilise par défaut 50 % de la RAM. Réglable par `memory` dans `%USERPROFILE%\.wslconfig`, puis `wsl --shutdown` (https://learn.microsoft.com/en-us/windows/wsl/wsl-config). Ne changer que si une mesure le justifie.
- Accès depuis Windows à `localhost:8080` : vérifié.

## Budget mémoire estimé (hypothèse, à mesurer avec `docker stats`)

Keycloak 1 Go, PostgreSQL 256 Mo, moteur 256 Mo, application démo 128 Mo : environ 1,7 Go. Fermer navigateurs et IDE gourmands pendant les campagnes.

## PostgreSQL

- Version 16 conservée : prise en charge par Keycloak, aucun motif de changement.
- Deux bases et deux rôles : `keycloak` et `risque`, sans droits croisés.
- Migrations du moteur : exécuteur SQL maison plutôt qu'Alembic ([[ADR-007 Dépendances minimales du moteur de risque]]). Keycloak gère son propre schéma.
- Aucun port publié par défaut.

## Compose (phase 4)

En place : secrets par `.env`, `healthcheck` et `depends_on: condition: service_healthy`, port sur `127.0.0.1`, images épinglées, deux bases. À venir : profil de simulation séparé. Mesures : [[Environnement Docker]].
