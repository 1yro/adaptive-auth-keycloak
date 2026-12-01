# Journal

## 2026-12-01 — Première mission

- Fait : audit machine, dépôt et coffre ; architecture, comparaisons, menaces, protocole, plan ; mémoire `docs/` et instructions Claude Code.
- Vérifié : versions et API sur sources officielles ; liens et structure par `scripts/check_docs.py`.
- Non vérifié : aucun composant exécuté (Docker absent).
- Suite : voir [[PROJECT_STATE]].

## 2026-12-01 — Validation et préparation de la phase 4

- Fait : ADR-001 à 005 acceptés par l'étudiant ; script d'installation de Docker écrit d'après la procédure officielle.
- Vérifié : syntaxe du script et détection des paquets incompatibles (lecture seule) ; documentation.
- Non vérifié : installation elle-même.

## 2026-12-01 — Phase 4 : environnement

- Fait : Docker installé par l'étudiant ; Compose réécrit, secrets générés, deux bases, README, test de fumée.
- Vérifié : 13 contrôles réussis, aussi après `down` puis `up` ; le test échoue bien si Keycloak est arrêté ; Compose refuse de démarrer sans variables.
- Non vérifié : clone neuf, autre machine, tenue en charge.

## 2026-12-01 — Phases 4 (clone neuf) et 5 (OIDC et prototype d'extensions)

- Fait : essai depuis un clone GitHub ; realm `adaptive` importé ; tests OIDC ; extensions Java (5 étapes, 1 écouteur) ; flux adaptatif à quatre niveaux ; script de provisionnement.
- Vérifié : 13 contrôles Docker sur clone neuf ; 13 tests OIDC et 8 tests de flux, plusieurs passages ; contrôles négatifs (client affaibli, garde du second facteur désactivée) ; points « à vérifier » de [[Keycloak]] tranchés ([[Prototype des extensions Keycloak]]).
- Non vérifié : autre machine, expirations de sessions, politique de mot de passe, enrôlement TOTP, signaux d'IP réels.

## 2026-12-01 — Phase 9 : simulation

- Fait : spécification figée (scenarios-v1), générateur reproductible par graine (légitimes A1 à B4, attaques C1 à C4b), rejeu des configurations C0 à C3 avec le vrai cœur du moteur, mesures du protocole avec intervalles de Wilson, graines réparties en développement, calibration et évaluation.
- Vérifié : 100 tests du simulateur ; 20 défauts volontaires détectés (deux tests renforcés après avoir laissé passer un défaut) ; fichiers identiques à graine égale ; parité du moteur entre stockage mémoire et PostgreSQL (3 défauts détectés) ; chaîne complète en environ 27 s.
- Discipline : la graine de développement a servi à contrôler la chaîne, sans régler quoi que ce soit ; aucun résultat consigné.
- Non fait : campagne d'évaluation, latence, analyse de sensibilité (phase 10).
- Détails : [[Scénarios et jeux de données]].

## 2026-12-01 — Phase 8 : Keycloak branché sur le moteur de risque

- Fait : client HTTP du moteur (délai 500 ms, repli « élevé »), écouteur d'événements asynchrone (échecs et succès), cookie d'appareil réutilisé ou non mémorisé selon le niveau, profil de laboratoire pour simuler les adresses, plages privées du simulateur.
- Vérifié : 10 tests de bout en bout avec le vrai moteur, répétés 3 fois et dans les deux ordres avec les autres suites ; 4 défauts volontaires détectés ; moteur arrêté et figé ; en-tête falsifié ignoré.
- Erreurs : suites qui se polluaient (source `fixed` laissée, adresses partagées), blocage testé par deux signaux à la fois.
- Non vérifié : latence réelle, rafales concurrentes, connexions clôturées par une action requise.
- Détails : [[Intégration Keycloak et moteur de risque]] ; décision proposée : [[ADR-008 Profil de laboratoire pour simuler les adresses]].

## 2026-12-01 — Phase 6 : comptes, sessions, TOTP

- Fait : 13 tests (politique et stockage des mots de passe, expirations, fermeture de session, enrôlement TOTP, cookies, formulaire falsifié ou rejoué) ; mapper d'audience ajouté au client `demo-app` après une anomalie d'introspection.
- Vérifié : 13/13, puis les trois autres suites E2E (13, 8) et le moteur de risque toujours verts après le changement de realm ; contrôles négatifs sur quatre réglages affaiblis.
- Non vérifié : expiration réelle de la session SSO, WebAuthn.
- Détails : [[Sécurité des comptes et des sessions]].

## 2026-12-01 — Phase 7 : moteur de risque

- Fait : cœur Python (neuf signaux, décision, pseudonymisation), API FastAPI authentifiée, historique PostgreSQL et migrations, service Compose durci, tests.
- Vérifié : 126 tests unitaires et 22 tests d'API ; 12 puis 6 défauts volontaires tous détectés ; historique conservé après redémarrage ; test de fumée complet ; aucune donnée personnelle en clair en base.
- Non vérifié : branchement à Keycloak, latence, justesse des poids, base de géolocalisation réelle.
- Décision proposée : [[ADR-007 Dépendances minimales du moteur de risque]].

## 2026-12-01 — Visualisation Lycoris

- Fait : plugin, tests, script d'installation, copie dans le coffre.
- Vérifié : 17 tests ; contrôle négatif détecté ; banc d'essai navigateur ; un bug de redessin reproduit puis corrigé.
- Correction : l'affichage d'abord noté comme confirmé ne venait pas du plugin, qui n'était pas activé.
- Puis : module activé par l'étudiant ; rendu et survol vus dans Obsidian, comptes conformes (30 notes, 70 liens).
- Non vérifié dans Obsidian : clic, zoom, filtres, formation, mise à jour automatique.

## 2026-12-02 — Phase 10 : calibration et évaluation

- Fait : calibration pré-enregistrée (106 essais, graines 101 à 103), politique figée `2026-12-01-c1` ; évaluation sur les graines 201 à 205 (référence et nomades, 30 % puis 0 % d'adresses listées) ; sensibilité ; rejeu réel d'une graine par l'API et PostgreSQL pour les deux politiques ; temps de connexion de bout en bout.
- Mesuré : adaptatif 9,8 % d'attaques réussies (tout C4b), légitimes sollicités 4,6 % (départ) et 0,0 % (calibrée) ; rejeu réel 0 différence sur 10 180 tentatives ; moteur médiane 3,3 à 3,6 ms ; +17,5 ms sur la connexion. Détail et écarts au pré-enregistrement : [[Résultats]].
- Constat : la calibration a trouvé un plateau et un seuil posé pile sur S1 + S2 ; la sensibilité le montre. Ma première lecture (marge due à S4) était fausse et a été corrigée après un diagnostic sur la graine de calibration.
- Non vérifié : tout hors synthétique ; coût réel d'une sollicitation ; plusieurs graines rejouées en réel.

## 2026-12-02 — Démonstration (phase 11)

- Fait : `scripts/demo.py`, six scènes sur la pile réelle (contexte familier, nouvel appareil, mot de passe volé, bourrage, moteur arrêté, cookie volé) ; note [[Démonstration]].
- Vérifié : trois exécutions ; la 3e (script final) conforme, code de sortie 0.
- Anomalie : à la 1re exécution, scène 6 en repli (Keycloak n'a pas joint le moteur juste après son redémarrage) ; non reproduite, cause non établie ; l'hypothèse d'un cache DNS est écartée par mesure.
- Non fait : application web (F-03), répétition sur une autre machine.

