# Environnement Docker : constats

## Mesures du 2026-12-01 (un seul relevé, au repos, juste après démarrage)

| Mesure | Valeur |
|---|---|
| Démarrage jusqu'aux deux services sains (volume neuf, images déjà téléchargées) | 43 s |
| Mémoire Keycloak | 751 Mio sur 1 Gio |
| Mémoire PostgreSQL | 92 Mio sur 384 Mio |
| Mémoire Windows libre avant démarrage | 0,8 Go |

Keycloak occupe déjà les trois quarts de sa limite : surveiller sous charge. Ce ne sont pas des résultats d'évaluation.

## Images

Épinglées par condensat dans le Compose : Keycloak 26.8.2 (750 Mo sur disque) et PostgreSQL 16.16 (667 Mo).

## Essai depuis un clone neuf (2026-12-01)

Clone de la branche depuis GitHub, `scripts/init_env.py`, `docker compose up -d --wait` : services sains en 58 s, 13 contrôles réussis. Projet Compose et port distincts (`COMPOSE_PROJECT_NAME`, `KEYCLOAK_PORT`) pour ne pas toucher aux données de développement ; volume de l'essai supprimé ensuite. Un seul poste.

## Arrêt automatique de WSL

Constaté le 2026-12-01 : après 180 s sans commande `wsl` depuis la session de test, la distribution Ubuntu était `Stopped` et `localhost:8080` injoignable. Contournement : garder un processus WSL ouvert (terminal ou `wsl -d Ubuntu -- sleep 7200`) ; utilisé avec succès pendant la phase 5. Avec `restart: unless-stopped`, les conteneurs repartent d'eux-mêmes au démarrage suivant de la distribution (constaté), mais Keycloak met alors une minute à redevenir prêt.

## Erreur rencontrée

**Symptôme** : trois contrôles d'isolation en échec alors que PostgreSQL refusait bien l'accès.
**Cause** : avec `set -o pipefail`, `commande_qui_doit_échouer | grep -q motif` renvoie l'échec de la première commande.
**Solution** : capturer la sortie, vérifier l'échec, puis chercher le motif (fonction `refused` de `scripts/smoke_test.sh`).

## Points de méthode

- Le healthcheck Keycloak interroge `/health/ready` sur le port 9000 avec bash : l'image n'a pas `curl`.
- PostgreSQL : l'image fait confiance aux connexions locales ; tester les mots de passe via l'adresse réseau du conteneur.
- `pg_isready -h 127.0.0.1` évite un « sain » prématuré pendant l'initialisation.
