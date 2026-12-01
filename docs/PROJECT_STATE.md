# PROJECT_STATE

Dernière mise à jour : 2026-12-01. Détails : [[Index]].

## Objectif actuel

Phase 5 : realm, connexion OIDC de bout en bout et prototype d'extension Keycloak ([[Plan d'implémentation]]).

## Architecture retenue (acceptée, non éprouvée à l'exécution)

Keycloak (identité, OIDC, MFA) + extensions Java minces (Authenticator, condition, Event Listener) + moteur de risque Python/FastAPI séparé + PostgreSQL (2 bases) + application cliente OIDC de démonstration + simulateur. Voir [[Architecture cible]].

## Technologies

| Élément | Choix | Vérification |
|---|---|---|
| Keycloak | 26.8.2 | démarré avec PostgreSQL |
| Java (extensions) | 21, compilé en conteneur | image officielle Keycloak sur OpenJDK 21 |
| Moteur de risque | Python + FastAPI | versions à fixer en phase 7 |
| PostgreSQL | 16.16 | démarré, isolation des bases testée |
| Conteneurs | Docker Engine 29.10.1 et Compose 5.8.1 dans WSL Ubuntu 26.04 | installés |
| MFA | TOTP, puis WebAuthn en comparaison | pris en charge par Keycloak |

## Fonctionnalités terminées

F-01 Environnement Docker, testée : `scripts/smoke_test.sh`, 13 contrôles réussis. Voir [[Fonctionnalités]].

F-17 [[Visualisation Lycoris]], testée : affichage et survol vus dans Obsidian.

## Fonctionnalités en cours

Aucune.

## Problèmes connus

1. RAM limitée : 7,7 Go au total ; Keycloak occupe 751 Mio sur 1 Gio au repos ([[Environnement Docker]]).
2. Anciens secrets faibles présents dans l'historique Git : ne pas les réutiliser.
3. Environnement non testé depuis un clone neuf ni sur une autre machine.
4. `start-dev` en HTTP : développement local uniquement. WSL s'arrête si aucun terminal n'est ouvert.
5. Faisabilité des extensions Keycloak vérifiée sur documentation et sources, **pas à l'exécution**.

État initial : [[Audit initial]].

## Décisions importantes (acceptées le 2026-12-01)

- [[ADR-001 Intégration par SPI et moteur externe]]
- [[ADR-002 Python pour le moteur de risque]]
- [[ADR-003 Versions de référence]]
- [[ADR-004 Politique de risque et mode dégradé]] (poids et seuils : hypothèses)
- [[ADR-005 Mémoire du projet dans le dépôt]]
- [[ADR-006 Visualisation par plugin Obsidian local]]

## Prochaine action concrète

Créer un realm de développement importé au démarrage (client OIDC avec PKCE, utilisateurs synthétiques, mots de passe fournis par variables), puis tester un flux Authorization Code de bout en bout.
