# Intégration Keycloak et moteur de risque (phase 8)

Exécutée le 2026-12-01. Architecture : [[Architecture cible]] ; moteur : [[Moteur de risque]], [[Constats du moteur de risque]] ; extensions : [[Prototype des extensions Keycloak]].

## Ce qui est branché

| Élément | Comportement |
|---|---|
| Étape d'évaluation | Après le mot de passe, appelle `POST /v1/evaluate` (nom du compte, adresse, User-Agent, cookie d'appareil) avec un délai de 500 ms. Moteur injoignable, trop lent, statut inattendu ou réponse illisible : niveau **élevé** |
| Source du niveau | `engine` (défaut) ou `fixed` (niveau de la configuration, pour tester le flux seul) |
| Écouteur d'événements | `LOGIN_ERROR` devient un événement `failure`, `LOGIN` un événement `success`, envoyés **en asynchrone** (file bornée) : un moteur arrêté perd l'événement, jamais la connexion |
| Étape finale | Risque faible ou modéré : l'appareil est mémorisé (cookie réutilisé s'il est connu). Risque élevé : aucun cookie, appareil non mémorisé |
| Enregistrement de l'appareil | Par l'écouteur, au `LOGIN` seulement, c'est-à-dire une fois l'authentification terminée, actions requises comprises : le cookie seul ne vaut rien |
| Secrets | Jeton de service et URL du moteur dans l'environnement de Keycloak, jamais dans la configuration des flux |

## Adresse cliente

Sans réglage, Keycloak voit la passerelle Docker. Le profil de laboratoire (`docker-compose.lab.yml`) lui fait croire `X-Forwarded-For` **uniquement** s'il vient de cette passerelle (`KC_PROXY_HEADERS`, `KC_PROXY_TRUSTED_ADDRESSES`). Décision : [[ADR-008 Profil de laboratoire pour simuler les adresses]].

- Une adresse **publique** annoncée par `X-Forwarded-For` fait exiger HTTPS par le realm (`sslRequired: external`) : réponse 400. Le simulateur emploie donc des plages **privées** (10.10/16 « France », 10.20/16 « États-Unis », 10.30/16 « Japon », 10.30.128/17 listé), ajoutées aux tables synthétiques du moteur, sans affaiblir le realm.
- Un en-tête falsifié envoyé depuis un autre conteneur est ignoré : l'adresse retenue est celle du conteneur (172.29.250.x).
- Changer le sous-réseau Docker d'un projet existant demande `docker compose up -d --force-recreate` : sinon les conteneurs conservés perdent leurs noms de service (« failed to resolve host »).

## Vérifications exécutées (10 tests, `tests/e2e/test_risk_integration.py`)

| Scénario | Résultat |
|---|---|
| Contexte entièrement familier | Mot de passe seul ; cookie d'appareil **réutilisé** |
| Appareil inconnu | Second facteur exigé ; aucun cookie avant le second facteur ni après un mauvais code ; après le bon code, cookie posé puis appareil **enregistré par le moteur** |
| Déplacement impossible (Paris puis Tokyo en 1 h) | Risque élevé : second facteur exigé, **aucun cookie** |
| Échecs sur 5 comptes depuis une adresse non listée | Critique : refus, même avec le bon mot de passe (S7 seul) |
| Adresse listée sans échec préalable | Critique : refus (S8 seul) |
| Échec de mot de passe | Parvient au moteur (S6 se déclenche) |
| Jeton d'appareil d'un autre compte | Inconnu pour ce compte (S1) |
| Moteur arrêté | Second facteur exigé, jamais l'accès simple ; journal `source=fallback` |
| Moteur figé | Coupé par le délai ; Keycloak répond (mesure unique : 0,78 s au total) |
| En-tête falsifié depuis un hôte non approuvé | Ignoré |

Contrôles négatifs (défaut volontaire, tests ciblés en échec, code restauré) : repli à risque faible, appareil mémorisé à risque élevé, tous les proxys crus, événements d'échec non envoyés.

## Erreurs et pièges

| Symptôme | Cause | Solution |
|---|---|---|
| Tous les niveaux à « élevé » alors que le moteur répond bien | Un autre test avait laissé le flux en source `fixed` | Chaque suite fixe sa source explicitement |
| Tests qui échouent après d'autres exécutions | Les échecs d'une adresse comptent 10 minutes (S7) ; adresses partagées entre tests | Une adresse neuve par test |
| Le test de blocage passait sans S7 | L'adresse listée (S8) suffisait à bloquer | Deux tests, un par signal |
| Introspection ou exécution impossible dans le conteneur du moteur | Système de fichiers en lecture seule | Copier par l'entrée standard |

## Limites

- Si une action requise (enrôlement TOTP) clôt la connexion dans une requête ultérieure, l'attribut de requête est perdu : la connexion est enregistrée sans appareil, qui reste donc inconnu la fois suivante.
- L'enregistrement des événements est asynchrone : l'historique peut retarder de quelques millisecondes à secondes ; une rafale de connexions simultanées peut évaluer avant l'enregistrement de la précédente.
- Le profil de laboratoire permet à quiconque joint Keycloak sur le poste de falsifier son adresse : à ne pas utiliser ailleurs.
- Latences non mesurées sérieusement (phase 10) ; les chiffres ci-dessus sont des observations isolées.
- Pas de réévaluation du risque pour une session SSO existante.

## Commande

```bash
python3 tests/e2e/test_risk_integration.py -v
```
