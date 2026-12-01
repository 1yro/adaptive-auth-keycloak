# Audit initial (2026-12-01)

## Machine

| Élément | Constat |
|---|---|
| Système | Windows 11 Professionnel, hyperviseur actif |
| Matériel | i5-11400H (6 cœurs, 12 threads), 7,7 Go de RAM (0,7 Go libre au moment du relevé), environ 298 Go libres |
| WSL | WSL 2, Ubuntu 26.04.1, systemd ; environ 3,7 Gio alloués |
| Docker / Podman | Absents (Windows et Ubuntu) |
| Java | JDK 27.0.1 ; Maven et Gradle absents du PATH |
| Python | 3.14.7 (Windows) ; `python3` présent dans WSL |
| Autres | Git 2.56, Node 26.13, VS Code, IntelliJ IDEA ; `gh` et `k6` absents |
| Ports 5432, 8080, 8000, 8081, 3000, 5000, 8443, 9000 | Aucun en écoute |

## Outils de travail

- **Obsidian 1.13.7** : un coffre personnel (12 notes, par matières, non versionné ; liens retour, propriétés, modèles et Bases activés ; aucun plugin communautaire configuré). Aucune note technique sur ce projet hors consignes générales ([[Cadrage]]).
- **Claude Code** (application de bureau) : réglages utilisateur minimaux, un agent personnel sans lien avec le projet, pas de `CLAUDE.md` global ; la commande `claude` n'est pas dans le PATH.
- Automatisation possible : instructions `CLAUDE.md`, règles par chemin, skill de clôture, script de vérification. Hooks et intégration continue : plus tard, si utiles.
- Aucun greffon Obsidian nécessaire : les notes sont des fichiers Markdown.

## Dépôt (commit d4c29e5)

Deux fichiers : `docker-compose.yml` et `.gitignore`.

| Problème | Effet | Correction (phase 4) |
|---|---|---|
| Mot de passe de base différent entre les deux services | Keycloak ne peut pas se connecter (déduit, non exécuté) | Une seule variable |
| Secrets triviaux versionnés | Compromission ; présents dans l'historique | `.env`, nouvelles valeurs, jamais réutiliser les anciennes |
| `8080:8080` | Exposé au réseau local | Lier à `127.0.0.1` |
| Pas de healthcheck | Démarrage non ordonné | `service_healthy` |
| Keycloak 26.0 | Version ancienne | [[ADR-003 Versions de référence]] |
| `start-dev` | Réservé au développement | Image construite et `start --optimized` à terme |

## Commandes qui ont fonctionné

Exécuter un script dans WSL depuis Git Bash (les guillemets sont déformés si on passe par `bash -lc` depuis PowerShell 5.1) :

```bash
export MSYS_NO_PATHCONV=1 WSL_UTF8=1
printf '%s\n' 'uname -a' 'free -h' | wsl.exe -d Ubuntu -- bash -s
```
