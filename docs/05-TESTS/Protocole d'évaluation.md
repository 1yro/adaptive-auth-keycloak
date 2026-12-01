# Protocole d'évaluation

Statut : **proposition**. Résultats dans [[Résultats]].

## Configurations comparées

| ID | Configuration |
|---|---|
| C0 | Mot de passe seul, sans protection |
| C1 | Mot de passe + détection de force brute |
| C2 | MFA systématique |
| C3 | Adaptative |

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

C5x teste la gestion des sessions, pas le score : résultats présentés séparément.

## Définitions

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

Graine fixée, générateur versionné, horodatages simulés, `policy_version`, commit et commande enregistrés avec chaque résultat.

## Validité : points à défendre

- **Circularité** : le même auteur écrit les signaux et les attaques. Réductions : scénarios figés avant réglage ; graines de calibration et d'évaluation distinctes ; scénarios adverses ; analyse de sensibilité des poids et seuils ; si possible jeu externe (voir [[État de l'art]]).
- Données synthétiques : les taux **ne se généralisent pas** à des utilisateurs réels.
- Latences dépendantes d'une machine modeste.
