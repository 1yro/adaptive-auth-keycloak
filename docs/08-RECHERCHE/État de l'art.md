# État de l'art (première passe, 2026-12-01)

Exploration rapide, **pas encore une revue de littérature**. Les articles n'ont pas été lus intégralement.

## Extension existante : mabartos/keycloak-adaptive-authn

D'après le README, la liste des évaluateurs et les notes de version :

- Extension Apache-2.0 ; version 1.0.4 ; Keycloak 26.6 et 26.7 déclarés pris en charge.
- Évaluateurs : navigateur, système, localisation, IP connue, heure, échecs, rôles, comportement, sessions concurrentes, reCAPTCHA, analyse par LLM externe.
- Algorithme par log-cotes annoncé comme produisant des probabilités calibrées ; formules non vues.
- Aucune évaluation chiffrée (faux positifs, jeu de données) dans les pages consultées. Un mémoire de Master est référencé, **non lu**.

**Positionnement proposé** (à valider avec l'enseignant) : ne pas rivaliser en richesse ; apporter un score transparent, sans service externe, et surtout un **protocole d'évaluation reproductible** comparant quatre configurations. Citer ce travail et le comparer honnêtement. Lire le mémoire avant d'affirmer une différence.

## Travaux académiques à lire

| Référence | Intérêt |
|---|---|
| Freeman, Jain, Dürmuth, Biggio, Giacinto, *Who Are You? A Statistical Approach to Measuring User Authenticity*, NDSS 2016 | Score statistique (IP, user-agent), attaquants visant le classifieur |
| Wiefling, Lo Iacono, Dürmuth, *Is This Really You?*, arXiv 2003.07622 | Pratiques d'authentification par le risque de grands services |
| Wiefling, Dürmuth, Lo Iacono, *What's in Score for Website Users*, FC 2021 | Choix des caractéristiques et pondérations |
| Wiefling, Jørgensen, Thunem, Lo Iacono, jeu de connexions pour l'authentification par le risque (arXiv 2206.15139 ; dépôt das-group/rba-dataset) | Jeu externe possible, synthétisé à partir de comportements réels |

L'usage du jeu externe demande de vérifier licence, colonnes, taille et compatibilité avec la règle « pas de données personnelles réelles ».

## Questions ouvertes

Comment comparer notre heuristique au modèle de Freeman sur un même jeu ? Quel coût pour l'implémenter comme référence ?
