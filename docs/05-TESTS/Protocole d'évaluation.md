# Protocole d'évaluation

Statut : **scénarios figés (scenarios-v1, 2026-12-01)** ; campagne d'évaluation faite (voir [[Pré-enregistrement de la campagne]]). Résultats dans [[Résultats]] ; construction des jeux dans [[Scénarios et jeux de données]].

## Configurations comparées

| ID | Configuration |
|---|---|
| C0 | Mot de passe seul, sans protection |
| C1 | Mot de passe + détection de force brute (modèle des paramètres documentés de Keycloak) |
| C2 | MFA systématique |
| C3 | Adaptative (cœur réel du moteur, politique donnée) |

## Scénarios étiquetés

| ID | Classe | Scénario |
|---|---|---|
| A1 | Légitime | Appareil, IP et horaire habituels |
| B1 | Légitime | Nouvel appareil |
| B2 | Légitime | Nouvelle IP, même pays |
| B3 | Légitime | Voyage ou VPN (nouveau pays) |
| B4 | Légitime | Horaire inhabituel, plus fautes de frappe |
| C1x | Attaque | Force brute |
| C2x | Attaque | Credential stuffing sur comptes de test |
| C3x | Attaque | Mot de passe volé, contexte nouveau |
| C4x | Attaque | Mot de passe volé, contexte imité (cas adverse) |
| C5x | Attaque | Rejeu de jeton, détournement de session |

C5x teste la gestion des sessions, pas le score : il n'est pas dans les jeux et reste couvert par les tests de la phase 6. Les scénarios C4a (contexte imité) et C4b (cookie volé) sont des cas **adverses** : un score fondé sur le contexte ne peut pas toujours les voir, et le rapport doit le montrer.

## Définitions

- **Unité** : la tentative dont le mot de passe est correct (c'est elle que Keycloak évalue). Un essai au mot de passe erroné est arrêté par le mot de passe dans toutes les configurations.
- Positif : tentative d'attaque.
- **Sollicitée** : niveau ≥ modéré. **Bloquée** : refus.
- Détection : attaque sollicitée ou bloquée, sous l'hypothèse explicite que l'attaquant n'a pas le second facteur.
- Faux positifs : mesurés deux fois (légitime sollicité ; légitime bloqué).
- FPR = FP / (FP + VN) ; FNR = FN / (FN + VP) ; rappel = VP / (VP + FN) ; précision = VP / (VP + FP).
- La précision dépend de la proportion d'attaques du jeu : toujours l'indiquer.

## Mesures

Taux ci-dessus avec effectifs et intervalle de confiance (Wilson) ; latence du moteur et du parcours (médiane, p95) ; sollicitations MFA pour 100 connexions légitimes ; étapes ajoutées par parcours.

L'ergonomie ressentie ne se déduit pas d'une simulation : elle demanderait des participants volontaires et un cadre validé par l'enseignant.

## Reproductibilité

Graine fixée, générateur versionné (empreinte du code et des données dans le manifeste), horodatages simulés, `policy_version`, commit et commande enregistrés avec chaque résultat.

## Pré-enregistrement

La méthode de calibration et d'évaluation est fixée dans [[Pré-enregistrement de la campagne]], rédigée avant tout calcul sur les graines de calibration et d'évaluation.

## Discipline des graines

Calibration `101` à `103`, évaluation `201` à `205`, développement `0` (fichier `simulator/seeds.json`). Les poids et seuils ne se règlent que sur la calibration ; l'évaluation n'est lancée qu'une fois la politique figée. Chaque résultat est donné **avec et sans** adresses d'attaque listées (`--listed-fraction`), les effectifs étant faibles pour C4b : agréger les graines et donner les intervalles.

## Validité : points à défendre

- **Circularité** : le même auteur écrit les signaux et les attaques. Réductions : scénarios figés avant réglage ; graines de calibration et d'évaluation distinctes ; scénarios adverses ; analyse de sensibilité des poids et seuils ; si possible jeu externe (voir [[État de l'art]]).
- Données synthétiques : les taux **ne se généralisent pas** à des utilisateurs réels.
- Latences dépendantes d'une machine modeste.
