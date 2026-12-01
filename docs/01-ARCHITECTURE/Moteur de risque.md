# Moteur de risque

Statut : **spécification initiale**. Tous les poids et seuils sont des **hypothèses** à évaluer. Le score (0 à 100) est une somme heuristique bornée, **pas une probabilité**.

## Signaux

| ID | Signal | Poids | Calcul | Justification | Limite | Test |
|---|---|---|---|---|---|---|
| S1 | Appareil inconnu | 30 | Pas de jeton d'appareil valide (haché en base) | Compte pris depuis une autre machine | Cookies effacés, navigation privée | Avec, sans, jeton falsifié, jeton d'un autre compte |
| S2 | Nouvelle IP | 10 | IP absente des succès récents | Contexte nouveau | IP dynamiques, mobile | IP vue / non vue |
| S3 | Pays inhabituel | 25 | Pays absent de l'historique | Accès distant | Voyage, VPN | Table IP->pays synthétique |
| S4 | Déplacement impossible | 40 | Distance / durée > 900 km/h | Deux lieux incompatibles | VPN, géolocalisation imprécise | Paires de connexions datées |
| S5 | Heure inhabituelle | 10 | Hors plage observée (au moins N succès) | Écart aux habitudes | Horaires variables, fuseaux | Autour des bornes, minuit |
| S6 | Échecs récents sur le compte | 5 par échec, max 25 | Fenêtre de 15 min | Force brute, devinette | Faute de frappe de l'utilisateur | 0, 1, 5, 20 échecs, expiration |
| S7 | Vélocité par IP | 40 | Échecs sur au moins 5 comptes distincts en 10 min | Credential stuffing, spraying | NAT partagé ; attaque distribuée | Un compte vs plusieurs comptes |
| S8 | Réputation IP | 35 | Présence dans une liste locale synthétique | Source connue comme abusive | Pas de réputation réelle dans le projet | IP listée / non listée |
| S9 | Famille de navigateur ou d'OS nouvelle | 10 | Analyse du user-agent | Changement d'environnement | En-tête falsifiable | Mise à jour mineure vs changement |

Empreinte de navigateur : **non retenue** au départ (intrusive, instable). Un cookie d'appareil et le user-agent suffisent à la première évaluation.

## Niveaux

| Niveau | Score | Action ([[ADR-004 Politique de risque et mode dégradé]]) |
|---|---|---|
| Faible | 0–29 | Mot de passe |
| Modéré | 30–59 | Second facteur ; succès => appareil mémorisé |
| Élevé | 60–100 | Second facteur obligatoire, appareil non mémorisé, événement de sécurité |
| Critique | ≥ 85 **et** S7 ou S8 | Refus temporaire et journalisation |

La condition « S7 ou S8 » évite de bloquer un voyageur légitime qui cumule S1, S2, S3, S4 et S5 : le blocage exige un indice d'attaque.

## Règles particulières

- **Démarrage à froid** (moins de N succès, N=3 en hypothèse) : S2, S3, S5, S9 neutralisés ; niveau plancher « modéré ».
- **Aucun second facteur enrôlé** et niveau ≥ modéré : refus, jamais d'enrôlement pendant une connexion risquée.
- **Empoisonnement de l'historique** : il n'est enrichi qu'après authentification complète (MFA comprise).
- **Donnée absente** : le signal est marqué « indisponible », journalisé, et non compté comme sûr.
- **Moteur indisponible** : niveau « élevé » appliqué par Keycloak.

## Configuration

Poids, seuils et fenêtres dans un fichier versionné ; chaque décision enregistre `policy_version` pour rejouer les expériences.

## Limites du modèle

Signaux corrélés comptés plusieurs fois (IP, pays, déplacement) ; poids non appris sur données réelles ; contournable par un attaquant qui imite le contexte de la victime. À mesurer dans [[Protocole d'évaluation]].
