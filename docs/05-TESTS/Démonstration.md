# Démonstration

Script : `scripts/demo.py`, à lancer dans WSL, pile démarrée (`docker compose up -d --wait`), à la racine du dépôt :

```
python3 scripts/demo.py --pause     # soutenance : attend Entrée entre les scènes
python3 scripts/demo.py             # d'un trait (environ 2 minutes)
```

Il crée un compte jetable (second facteur TOTP), joue six scènes contre Keycloak et le vrai moteur, affiche pour chacune la décision du moteur (niveau, score, signaux déclenchés et leur raison) puis ce que Keycloak a fait, et supprime le compte. Code de sortie 0 si les six scènes sont conformes. Les valeurs du moteur sont celles de la politique de départ (`2026-12-01-h1`) chargée dans le conteneur ; c'est la politique à montrer, la calibrée étant fragile ([[Résultats]]).

## Ce qui est réel et ce qui est simulé

| Réel | Simulé |
|---|---|
| Keycloak, ses extensions, le flux adaptatif, le TOTP | Adresses sources : en-tête `X-Forwarded-For` du profil de laboratoire ([[ADR-008 Profil de laboratoire pour simuler les adresses]]) |
| Le moteur de risque, PostgreSQL, les décisions affichées | Pays : plages privées 10.10 = « France », 10.30 = « Japon » (tables de laboratoire) |
| L'arrêt et le redémarrage du moteur | L'historique d'Alice : quatre connexions des quatre derniers jours, injectées dans le moteur |

## Les six scènes

| # | Scène | Décision du moteur | Réaction de Keycloak | Message pour le jury |
|---|---|---|---|---|
| 1 | Alice chez elle | faible, 0 | mot de passe seul | le confort est préservé quand le contexte est familier |
| 2 | Nouvel appareil | modéré, 30 (S1) | TOTP demandé ; faux code refusé ; bon code accepté, appareil mémorisé ; ensuite mot de passe seul | la friction est proportionnée et apprend |
| 3 | Mot de passe volé, autre pays | élevé, 100 (S1, S2, S3, S4, S9) | TOTP demandé ; l'attaquant n'a pas le téléphone, son code deviné est refusé | le mot de passe seul ne suffit plus à l'attaquant |
| 4 | Bourrage d'identifiants sur cinq comptes | critique, 100 (S7 en plus) | refus avec le bon mot de passe, sans second facteur proposé | un contexte clairement abusif est coupé net |
| 5 | Moteur arrêté | — (repli) | second facteur exigé même en contexte familier, jamais l'accès simple | dégradation sûre ([[ADR-004 Politique de risque et mode dégradé]]) |
| 6 | Cookie d'appareil volé, même adresse | faible, 5 | mot de passe seul : accès accordé | **la limite** : le score ne voit pas ce cas (C4b, 75/75 dans [[Résultats]]) |

Finir par la scène 6 est voulu : montrer soi-même la limite avant que le jury la trouve. La parade est hors du score (liaison de la session à l'appareil, durée courte, réévaluation en cours de session).

## Résultat des exécutions

| Exécution | Résultat |
|---|---|
| 1 (2026-12-02) | scènes 1 à 5 conformes ; **scène 6 : accès refusé** au lieu d'accordé |
| 2 (2026-12-02) | six scènes conformes, code de sortie non relevé |
| 3 (2026-12-02, script dans son état final) | six scènes conformes, code de sortie 0 |

**Anomalie de l'exécution 1, non expliquée.** Les journaux de Keycloak montrent, au moment de la scène 6, une erreur de connexion au moteur (`ConnectException`) puis un repli (`source=fallback`, niveau élevé) : Keycloak a donc exigé le second facteur, ce qui est le comportement sûr, mais la démonstration attendait un accès. Hypothèse écartée par mesure : un changement d'adresse du conteneur avec cache DNS (l'adresse reste 172.29.250.3 et Keycloak utilise le moteur 7 secondes après le redémarrage). Cause non établie ; non reproduite sur deux exécutions. Parade ajoutée : 3 secondes de repos après le redémarrage du moteur. À revérifier avant la soutenance.

## Préparation avant de présenter

1. Démarrer la pile (`wsl -d Ubuntu -- docker compose up -d --wait`) et garder WSL ouvert (`wsl -d Ubuntu -- sleep 7200`).
2. Lancer une fois la démonstration entière pour réchauffer la pile et vérifier les six « conforme ».
3. Prévoir 3 à 4 minutes avec les commentaires. La scène 5 dure environ 45 secondes (attente du pas TOTP suivant, le même code ne pouvant servir deux fois).

## Limites

- Ligne de commande, pas d'application web (F-03 reste non faite) ; Keycloak est montré à travers ses réponses, pas à travers son écran de connexion.
- Une seule exécution du moteur à la fois, historique injecté : ce n'est pas une mesure de performance (voir [[Résultats]] pour les mesures).
- L'historique pseudonymisé du compte jetable reste dans le moteur jusqu'à la purge (90 jours) ; aucune donnée personnelle réelle n'est en jeu.
