# Cadrage

## Sujet

Conception et évaluation d'un système d'authentification adaptative : ajuster les contrôles selon un niveau de risque estimé à la connexion.

## Attendus universitaires

Repris de la note personnelle de consignes (lue le 2026-12-01) :

- Livrables : un rapport et un prototype.
- Réunion de suivi toutes les 2 à 3 semaines.
- Démarche : explorer le sujet, comprendre l'objectif, étudier l'existant, proposer une solution (idée, conception, réalisation, démonstration).
- Une recherche d'orientation est à soumettre à l'enseignant.

Échéances et barème détaillé : **à préciser** (non trouvés).

## Question de recherche (proposition)

Par rapport à un mot de passe seul et à une MFA systématique, une politique adaptative à signaux explicables réduit-elle les sollicitations des utilisateurs légitimes tout en arrêtant les scénarios d'attaque simulés ? À quel coût en faux positifs et en latence ?

## Périmètre

Inclus : connexion navigateur OIDC, scoring explicable, MFA conditionnelle, blocage temporaire, évaluation sur données synthétiques.

Exclus sauf décision contraire : apprentissage automatique, services tiers (réputation, CAPTCHA, LLM), empreinte de navigateur avancée, haute disponibilité, production.

Voir [[État de l'art]] et [[Protocole d'évaluation]].
