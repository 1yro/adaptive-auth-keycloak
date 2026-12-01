# PROJECT_STATE

Dernière mise à jour : 2026-12-02. Détails : [[Index]].

## Objectif actuel

Phase 11 : rapport et soutenance. Phases 1 à 10 terminées (campagne d'évaluation faite, résultats dans [[Résultats]]). Démonstration scriptée prête : [[Démonstration]]. Voir [[Plan d'implémentation]] et [[Protocole d'évaluation]].

## Architecture retenue (acceptée, exécutée de bout en bout)

Keycloak (identité, OIDC, MFA) + extensions Java minces (évaluation, condition, garde du second facteur, cookie d'appareil, écouteur d'événements) + moteur de risque Python/FastAPI + PostgreSQL (2 bases). Keycloak appelle le moteur après le mot de passe ; l'écouteur lui envoie échecs et succès. Voir [[Architecture cible]].

## Technologies

| Élément | Choix | Vérification |
|---|---|---|
| Keycloak | 26.8.2 + extensions du projet (image construite) | exécuté |
| Java (extensions) | 21, compilé en conteneur Maven, client HTTP du JDK | exécuté |
| Moteur de risque | Python 3.13, FastAPI 0.165, psycopg 3.3, dépendances épinglées | exécuté, 127 + 22 tests |
| PostgreSQL | 16.16 | exécuté |
| Conteneurs | Docker Engine 29.10.1, Compose 5.8.1, WSL Ubuntu 26.04 ; profil de laboratoire (réseau 172.29.250.0/24) | exécuté |
| MFA | TOTP (testé) ; WebAuthn en comparaison (à faire) | TOTP exécuté |
| Simulateur | `simulator/`, Python standard, jeux par graine, rejeu C0 à C3 et mesures | exécuté, 128 tests ; campagne de la phase 10 faite |

## Fonctionnalités terminées

F-01 à F-02, F-04 à F-06, F-08 à F-11, F-13, F-14, F-17 : testées. Voir [[Fonctionnalités]].

## Fonctionnalités en cours

F-12 journalisation et explication : le moteur enregistre décisions et signaux ; rien de lisible côté Keycloak.

## Problèmes connus

1. Le profil de laboratoire fait croire `X-Forwarded-For` depuis la passerelle Docker : n'importe qui sur le poste peut falsifier son adresse ([[ADR-008 Profil de laboratoire pour simuler les adresses]]).
2. Une adresse publique simulée ferait exiger HTTPS : le simulateur doit utiliser les plages privées 10.10/16, 10.20/16, 10.30/16.
3. Deux échecs en moins d'une seconde verrouillent un compte 60 s (faux positifs, déni de service).
4. Si une action requise clôt la connexion dans une requête ultérieure, l'appareil n'est pas enregistré ([[Intégration Keycloak et moteur de risque]]).
5. Envoi des événements asynchrone et perdu si le moteur est arrêté ; pas de réévaluation du risque pour une session SSO existante.
6. Poids et seuils : hypothèses réglées sur des données synthétiques. Mesuré (phase 10) : 9,8 % d'attaques réussies, toutes C4b (cookie volé, même adresse : plafond de conception) ; la politique calibrée n'améliore que les fausses alertes (4,6 % → 0,0 %) et tient sur des scores pile au seuil (sensibilité : seuil +10 → 31,9 % d'attaques réussies). Aucune politique n'est recommandée en production ([[Résultats]]).
   Géolocalisation et réputation synthétiques ; liste de réputation écrite par l'auteur des attaques (résultats donnés avec et sans).
7. Le flux adaptatif est créé par `keycloak/provision_flows.py`, pas par l'import du realm ; l'API d'authentification de Keycloak est interne : retester à chaque montée de version.
8. RAM limitée ; WSL s'arrête sans processus ouvert ([[Environnement Docker]]).
9. Anciens secrets faibles dans l'historique Git : ne pas les réutiliser.
10. Pas d'application web de démonstration (F-03) ; le client de test n'exécute pas de JavaScript.

## Décisions importantes

Acceptées le 2026-12-01 (ADR-001 à 008) :
- [[ADR-001 Intégration par SPI et moteur externe]]
- [[ADR-002 Python pour le moteur de risque]]
- [[ADR-003 Versions de référence]]
- [[ADR-004 Politique de risque et mode dégradé]] (poids et seuils : hypothèses)
- [[ADR-005 Mémoire du projet dans le dépôt]]
- [[ADR-006 Visualisation par plugin Obsidian local]]
- [[ADR-007 Dépendances minimales du moteur de risque]]
- [[ADR-008 Profil de laboratoire pour simuler les adresses]]

## Prochaine action concrète

Phase 11 : (1) plan du rapport et de la soutenance : problème, architecture, modèle de menaces, méthode, résultats négatifs inclus ; (2) répéter la démonstration (`python3 scripts/demo.py --pause`) et revérifier l'anomalie de la scène 6 vue une fois ; (3) vérifier la reproduction sur une autre machine ; (4) option : F-12 explication visible, F-03 application de démonstration, WebAuthn.
