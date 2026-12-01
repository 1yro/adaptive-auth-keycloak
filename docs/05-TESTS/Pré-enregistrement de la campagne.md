# Pré-enregistrement de la campagne d'évaluation

Rédigé le **2026-12-01, avant tout calcul sur les graines de calibration (101 à 103) et d'évaluation (201 à 205)**. La graine de développement (0) a seulement servi à contrôler la chaîne. Ce texte fixe la méthode ; tout écart est consigné dans [[Résultats]], sous « Écarts au pré-enregistrement ». Contexte : [[Protocole d'évaluation]], [[Scénarios et jeux de données]].

## Empreintes figées au moment de la rédaction (SHA-256)

| Élément | Empreinte |
|---|---|
| Générateur (rng, spec, generate, profiles) | `fdd3b232f6c0b74c05be36b5a8834eb689e16f8c1fa9c6794802fbe0bab40835` |
| Rejeu et mesures (replay, metrics, run, live) | `9da50883294eda4af02073817b7d2a73d85cbef2676d2840229c73162c0bee3f` |
| Cœur du moteur (`risk-engine/risk_engine/*.py`) | `2fef8785e5140f88f4d525b9dae4de9457b9fa2e684de8746c34c62932c5892b` |
| Politique de départ (`policy/default.json`, version `2026-12-01-h1`) | `dc7719f41e9a5ccfa5089e23ace6d1063997a90c5e89a2821c92d00b49318095` |
| Tables de localisation et de réputation | `eae116e1a40a87a04abcceb972b4bb4bd82e0d38a8e5fa6e465946b6476525c2` |

Le dépôt n'est pas committé à ce stade : les empreintes tiennent lieu de référence de version.

## Ce que l'on attend (hypothèses, écrites avant de mesurer)

Ces attentes viennent de la conception et d'un contrôle d'ordre de grandeur sur la graine de développement ; elles ne sont **pas** des résultats.

| ID | Attendu |
|---|---|
| A1 | Le flux adaptatif sollicite moins de 10 % des connexions légitimes, contre 100 % pour le second facteur systématique |
| A2 | Il laisse passer moins d'attaques que le mot de passe seul et que la détection de force brute, sans tout arrêter : entre 5 % et 20 % d'attaques réussies |
| A3 | Le cookie volé sur la même adresse (C4b) passe presque toujours : le score ne peut pas le voir |
| A4 | Les mots de passe volés en contexte nouveau (C3) sont presque toujours arrêtés |
| A5 | Le réglage sur la calibration améliore peu la politique de départ (moins de 3 points d'attaques réussies) |
| A6 | Moins de 0,5 % des connexions légitimes sont bloquées ; la détection de force brute seule en bloque quelques-unes par effet de bord |
| A7 | Sans adresse d'attaque listée, les attaques réussies augmentent d'au plus 5 points |
| A8 | Moteur : médiane inférieure à 20 ms et p95 inférieur à 50 ms ; surcoût du parcours de connexion inférieur à 150 ms |

## Calibration

- **Données** : graines 101, 102, 103, avec 30 % puis 0 % d'adresses d'attaque listées (six jeux, appariés : mêmes comptes, mêmes connexions, seules les adresses d'attaque changent), population de référence.
- **Ce qui se règle** : les neuf poids et les trois seuils. Le reste (fenêtres, paramètres, règle « le blocage exige S7 ou S8 », scénarios) est figé.
- **Espace** : poids = poids de départ multiplié par 0, 0,5, 1, 1,5 ou 2 (plafonné à 100) ; seuil modéré dans {20, 25, 30, 35, 40}, élevé dans {50, 60, 70}, critique dans {75, 85, 95}.
- **Recherche** : l'essai 0 est la politique de départ ; 60 essais aléatoires (générateur de graine 7) ; puis un seul passage de descente par coordonnées autour du meilleur essai admissible (S1 à S9, puis les trois seuils, chaque valeur de la grille essayée, acceptée seulement si elle améliore selon la règle ci-dessous). Tous les essais sont journalisés, y compris les mauvais.
- **Admissibilité** (comptes cumulés sur les six jeux) : légitimes sollicités ou bloqués au plus 8 % ; légitimes bloqués au plus 0,5 %. Le plafond de 8 % est un choix de départ (réduction d'au moins 92 % des sollicitations par rapport au second facteur systématique), pas une valeur mesurée.
- **Classement des admissibles** : (1) taux d'attaques réussies, arrondi par paliers de 0,5 point, le plus bas ; (2) à égalité, taux de légitimes sollicités le plus bas ; (3) à égalité, somme des écarts absolus des poids à la politique de départ la plus petite.
- **Gel** : la politique retenue est écrite dans `risk-engine/policy/calibrated-v1.json` (version `2026-12-01-c1`) avant toute évaluation, puis ne change plus. Si la politique de départ est la meilleure, c'est elle qui est conservée et on le dit.
- **Biais connu** : la calibration utilise le même générateur que l'évaluation : elle est « dans la distribution ». La population « nomades » (plus d'appareils neufs, de voyages, de VPN, de nuits, de cookies perdus) est la seule vérification hors distribution.

## Évaluation

- **Graines** : 201 à 205, population de référence, adresses d'attaque listées à 30 % puis à 0 %.
- **Configurations** : mot de passe seul, détection de force brute, second facteur systématique, adaptatif avec la politique de départ, adaptatif avec la politique calibrée.
- **Mesures** : celles du protocole, comptes cumulés sur les cinq graines, intervalles de Wilson à 95 % (les tentatives d'une même campagne ne sont pas indépendantes : les intervalles sont indicatifs), plus le minimum et le maximum par graine, la ventilation par scénario et la part de campagnes compromises.
- **Hors distribution** : population « nomades » sur les mêmes graines, politiques de départ et calibrée.
- **Sensibilité** (politique calibrée, graines d'évaluation, 30 % d'adresses listées) : un poids à la fois multiplié par 0,5 puis 1,5 ; un seuil à la fois décalé de −10 puis +10 (ordre des seuils conservé). Elle décrit la fragilité, elle ne sert pas à re-régler.
- **Rejeu réel** : une graine d'évaluation complète passe par l'API du moteur et PostgreSQL ; les décisions doivent être identiques au rejeu hors ligne, pour la politique de départ puis pour la politique calibrée.
- **Latence** : temps du moteur (côté serveur et aller-retour HTTP) sur ce rejeu ; temps de connexion complet de bout en bout dans Keycloak (flux standard, flux adaptatif à niveau fixé, flux adaptatif avec le moteur), cent connexions chacun après dix de chauffe, médiane et p95, sur ce poste (7,7 Go de mémoire).
- **Expérience utilisateur** : sollicitations pour 100 connexions, mesurées ; le coût en secondes reste une hypothèse (15 s par sollicitation) et n'est jamais présenté comme mesuré.

## Résultats négatifs

Si une attente est démentie, ou si la calibration n'améliore rien, ou si un contrôle échoue, le résultat est publié tel quel dans [[Résultats]] avec son interprétation. Aucun jeu, aucune graine ni aucune mesure ne sera écarté après coup.

## Écarts

Tout écart (correction de bug, essai supplémentaire, paramètre changé) est daté et justifié dans [[Résultats]]. Une correction qui modifie le générateur ou les scénarios invalide les résultats antérieurs et impose de recommencer.
