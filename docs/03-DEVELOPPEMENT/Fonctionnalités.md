# Fonctionnalités

États : À étudier, À développer, En cours, Implémentée, Testée, Validée.

| ID | Fonctionnalité | Priorité | Phase | État | Preuve de test |
|---|---|---|---|---|---|
| F-01 | Environnement Docker Compose reproductible | P0 | 4 | Testée | `scripts/smoke_test.sh`, 13/13 le 2026-12-01 (poste de développement) |
| F-02 | Realm importé, client OIDC, PKCE | P0 | 5 | À développer | — |
| F-03 | Application de démonstration | P1 | 5 | À développer | — |
| F-04 | Politique de mots de passe et force brute | P0 | 6 | À développer | — |
| F-05 | Sessions et jetons (durées, rotation) | P0 | 6 | À développer | — |
| F-06 | MFA TOTP, enrôlement à la création du compte | P0 | 6 | À développer | — |
| F-07 | WebAuthn / passkeys | P2 | 6 | À étudier | — |
| F-08 | Moteur de risque et politique configurable | P0 | 7 | À développer | — |
| F-09 | Extensions Keycloak (évaluation, condition, validation) | P0 | 5 puis 8 | À étudier | — |
| F-10 | Event Listener des échecs | P0 | 8 | À étudier | — |
| F-11 | Cookie d'appareil de confiance | P1 | 8 | À étudier | — |
| F-12 | Journalisation et explication des décisions | P1 | 7-8 | À développer | — |
| F-13 | Générateur de données synthétiques et rejeu | P0 | 9 | À développer | — |
| F-14 | Scénarios d'attaque simulés | P1 | 9 | À développer | — |
| F-15 | Campagne d'évaluation et rapport | P0 | 10 | À développer | — |
| F-16 | DPoP | P3 | option | À étudier | — |
| F-17 | Visualisation Lycoris du graphe des notes | P3 | option | Testée | 17 tests, banc navigateur ; affichage et survol vus dans Obsidian (2026-12-01) |

P0 : indispensable à la démonstration. P1 : important. P2/P3 : si le temps le permet.
