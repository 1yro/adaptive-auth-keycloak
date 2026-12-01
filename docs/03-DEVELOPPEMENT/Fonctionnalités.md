# Fonctionnalités

États : À étudier, À développer, En cours, Implémentée, Testée, Validée.

| ID | Fonctionnalité | Priorité | Phase | État | Preuve de test |
|---|---|---|---|---|---|
| F-01 | Environnement Docker Compose reproductible | P0 | 4 | Testée | `scripts/smoke_test.sh`, 13/13 le 2026-12-01 (poste de développement) |
| F-02 | Realm importé, client OIDC, PKCE | P0 | 5 | Testée | `tests/e2e/test_oidc.py`, 13/13 le 2026-12-01 |
| F-03 | Application de démonstration | P1 | 5 | À développer | — |
| F-04 | Politique de mots de passe et force brute | P0 | 6 | Testée | `test_accounts_sessions.py` (longueur 15, notUsername, hachage argon2) et `test_oidc.py` (verrouillage), 2026-12-01 |
| F-05 | Sessions et jetons (durées, rotation) | P0 | 6 | Testée | expirations du code et du jeton, rotation, fermeture de session, compte désactivé, cookies, 2026-12-01 |
| F-06 | MFA TOTP, enrôlement à la création du compte | P0 | 6 | Testée | enrôlement avec code valide exigé, puis second facteur imposé, rejeu refusé, 2026-12-01 |
| F-07 | WebAuthn / passkeys | P2 | 6 | À étudier | — |
| F-08 | Moteur de risque et politique configurable | P0 | 7 | Testée | 127 tests unitaires, 25 tests d'API, de base et de parité mémoire/PostgreSQL ; branché à Keycloak (F-09), 2026-12-01 |
| F-09 | Extensions Keycloak (évaluation, condition, validation) | P0 | 5 puis 8 | Testée | `test_risk_integration.py` (10 tests) et `test_adaptive_flow.py` (8), 2026-12-01 ; contrôles négatifs |
| F-10 | Event Listener des échecs | P0 | 8 | Testée | échecs et succès atteignent le moteur (S6, S7, appareil enregistré), 2026-12-01 |
| F-11 | Cookie d'appareil de confiance | P1 | 8 | Testée | réutilisé si connu, absent à risque élevé, enregistré après la connexion complète, lié au compte |
| F-12 | Journalisation et explication des décisions | P1 | 7-8 | En cours | décisions et signaux enregistrés par le moteur ; Keycloak journalise niveau, source et score ; pas d'explication visible dans Keycloak |
| F-13 | Générateur de données synthétiques et rejeu | P0 | 9 | Testée | 100 tests du simulateur, 20 défauts volontaires détectés, fichiers identiques à graine égale, parité mémoire/PostgreSQL, 2026-12-01 |
| F-14 | Scénarios d'attaque simulés | P1 | 9 | Testée | C1 à C4b générés et rejoués (hors Keycloak) ; un sous-ensemble passe aussi par Keycloak dans `test_risk_integration.py` |
| F-15 | Campagne d'évaluation et rapport | P0 | 10-11 | En cours | campagne exécutée et consignée dans [[Résultats]] (128 tests du simulateur, rejeu réel sans différence, latence mesurée) ; rapport à rédiger (phase 11) |
| F-16 | DPoP | P3 | option | À étudier | — |
| F-17 | Visualisation Lycoris du graphe des notes | P3 | option | Testée | 17 tests, banc navigateur ; affichage et survol vus dans Obsidian (2026-12-01) |

P0 : indispensable à la démonstration. P1 : important. P2/P3 : si le temps le permet.
