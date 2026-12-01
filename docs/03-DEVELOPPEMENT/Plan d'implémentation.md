# Plan d'implémentation

Une phase se termine quand son critère de sortie est **exécuté et constaté**.

| Phase | Contenu | Critère de sortie | État |
|---|---|---|---|
| 1 | Audit | [[Audit initial]] rédigé | Fait |
| 2-3 | Besoins, architecture, comparaisons | ADR validés par l'étudiant | Fait (2026-12-01) |
| 4 | Docker : correction du Compose, `.env.example`, healthchecks | `docker compose up` depuis un clone neuf, Keycloak prêt, aucun secret versionné | Fait (2026-12-01) : clone neuf depuis GitHub, 58 s, 13 contrôles ; autre machine non essayée |
| 5 | Realm, OIDC, **prototype SPI** | Connexion OIDC de bout en bout ; une condition factice change le flux ; points « à vérifier » de [[Keycloak]] tranchés | Fait (2026-12-01), voir [[Prototype des extensions Keycloak]] |
| 6 | Comptes, sessions, TOTP, force brute | Tests automatisés de verrouillage, rotation, expiration | Fait (2026-12-01), voir [[Sécurité des comptes et des sessions]] |
| 7 | Moteur de risque | Tests unitaires par signal ; API authentifiée | Fait (2026-12-01), voir [[Constats du moteur de risque]] |
| 8 | Intégration | Quatre niveaux démontrés ; panne du moteur => MFA | Fait (2026-12-01), voir [[Intégration Keycloak et moteur de risque]] |
| 9 | Simulation | Jeux reproductibles par graine, scénarios A, B, C | Fait (2026-12-01), voir [[Scénarios et jeux de données]] |
| 10 | Évaluation | Mesures dans [[Résultats]] avec configuration et commit | Faite le 2026-12-02 ; commit à faire |
| 11 | Rapport et soutenance | Démonstration répétée sur une autre machine | En cours : démonstration scriptée faite ([[Démonstration]]) ; rapport et reproduction à faire |

## Priorités

1. Lever le risque technique principal tôt : prototype SPI dès la phase 5 (si échec, repli sur l'option B ou C de [[Architecture cible]]).
2. Construire une tranche verticale minimale : S1, S6 et deux niveaux, avant d'ajouter des signaux.
3. Écrire les scénarios d'évaluation **avant** de régler les poids.

## Préparable en parallèle (sans Docker)

Moteur de risque pur (signaux et politique) avec ses tests, scénarios étiquetés, état de l'art pour l'enseignant.

## Risques du projet

| Risque                           | Effet                                      | Réduction                                            |
| -------------------------------- | ------------------------------------------ | ---------------------------------------------------- |
| RAM insuffisante                 | Pile instable, mesures de latence bruitées | Docker Engine WSL, limites mémoire, mesures répétées |
| API interne Keycloak             | Rupture après montée de version            | Version épinglée, SPI mince, test d'intégration      |
| Évaluation circulaire            | Résultats peu défendables                  | Voir [[Protocole d'évaluation]]                      |
| Périmètre trop large             | Prototype inachevé                         | Priorités P0 d'abord                                 |
| Java 27 local non pris en charge | Build non conforme                         | Compilation en conteneur JDK 21                      |
