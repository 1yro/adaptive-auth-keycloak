# Résultats

Campagne de la phase 10, exécutée les 2026-12-01 et 2026-12-02 selon [[Pré-enregistrement de la campagne]] (rédigé avant tout calcul). Méthode : [[Protocole d'évaluation]] ; jeux : [[Scénarios et jeux de données]]. Tous les chiffres viennent de fichiers de `simulator/results/phase10/` (`calibration-trials.jsonl`, `calibration-summary.json`, `evaluation.json`, `evaluation.md`, `live-*.json`, `latency-login.json`). Rien n'est retouché après coup.

**Ce que ces résultats sont** : des mesures sur des données **synthétiques** produites par un générateur que j'ai écrit, avec une géolocalisation et une réputation d'adresses **synthétiques**. Ils décrivent le comportement du système face à ces scénarios, pas son efficacité réelle. Le commit n'existe pas encore : les empreintes SHA-256 tiennent lieu de version.

## En une page

- **L'adaptatif sollicite beaucoup moins que le second facteur systématique (C2) et laisse passer 9,8 % des attaques**, contre 100 % pour le mot de passe seul (C0) et 88,7 % avec la seule détection de force brute (C1). C2 en laisse passer 0 %, mais sollicite 100 % des connexions légitimes.
- **Les 9,8 % restants sont exactement un scénario : le cookie volé depuis la même adresse (C4b), 75 tentatives sur 75 réussies.** Le score ne peut pas le voir, comme prévu. Aucun réglage des poids n'y change quoi que ce soit : c'est un plafond de conception, pas un défaut de réglage.
- **La calibration n'a rien amélioré côté attaques** (même 9,8 %) mais a fait tomber les légitimes sollicités de 4,6 % à 0,0 %. Ce gain est **fragile** : elle a relevé le seuil modéré de 30 à 40, ce qui supprime les alertes sur « appareil inconnu » seul (S1 = 30), mais le scénario C4a n'est plus arrêté que par S1 + S2 = 30 + 10 = 40, *exactement* le seuil. Un seuil à +10 fait passer les attaques réussies de 9,8 % à 31,9 % ; un seuil à −10 ramène 3,4 % de légitimes sollicités.
- **Sur la population « nomades » (hors distribution)**, la politique de départ sollicite 10,2 % des légitimes ; la calibrée 0,1 %, sans perte d'efficacité notable. La calibration ne s'est donc pas effondrée hors distribution, mais les nomades partagent le même générateur : ce n'est pas une preuve de robustesse réelle.
- **Moteur** : médiane 3,3 à 3,6 ms côté serveur, p95 4,6 à 5,7 ms. **Parcours de connexion** : +17,5 ms (médiane) par rapport au flux standard. Valeurs de ce poste, contexte familier seulement.
- **Le déploiement réel et le rejeu hors ligne donnent les mêmes décisions** : 0 différence sur 10 180 tentatives, pour chacune des deux politiques.

## Conditions

| Élément | Valeur |
|---|---|
| Graines | calibration 101 à 103 ; évaluation 201 à 205 ; contrôle de chaîne 0 |
| Population | 200 comptes, 30 jours d'historique, 14 jours de test ; « référence » et « nomades » |
| Adresses d'attaque listées | 30 % puis 0 % (jeux appariés) |
| Machine | Windows 11, 7,7 Go de mémoire ; simulation Python 3.14.7 (hôte) ; moteur dans un conteneur Python 3.13 (192 Mo) ; mesures de connexion lancées depuis WSL (Python 3.14.4) |
| Politiques | départ `2026-12-01-h1` (SHA `dc7719f4…`) ; calibrée `2026-12-01-c1` (SHA `75243e1f…`) |
| Intervalles | Wilson à 95 %, **indicatifs** : les tentatives d'une même campagne ne sont pas indépendantes |

Unité de mesure : la tentative dont le mot de passe est correct. Hypothèse explicite : l'attaquant n'a jamais le second facteur, le propriétaire l'a toujours.

## Calibration (graines 101 à 103, 14 780 connexions légitimes, 906 occasions d'attaque)

- 106 essais : la politique de départ, 60 aléatoires, 45 de descente ; 91 admissibles, 15 non (plus de 8 % de légitimes sollicités).
- **Retenu : l'essai 91** (descente), écrit dans `calibrated-v1.json` avant toute évaluation. Poids S1 30, S2 10, S3 13, **S4 0**, S5 10, S6 3, S7 40, S8 35, **S9 0** ; seuils modéré **40**, élevé 60, critique 75.
- **Plateau, pas optimum** : 59 des 91 essais admissibles ont *exactement* le même nombre d'attaques réussies (90 sur 906), qui est le plancher structurel du scénario C4b. Le classement a donc été décidé par le second critère (légitimes sollicités : 684 pour la politique de départ, 2 pour la retenue) puis par la distance aux poids de départ. L'algorithme a été suivi tel que pré-enregistré ; le gagnant n'est pas « le meilleur » dans un sens fort, il est le premier d'un grand ensemble d'ex æquo selon un critère secondaire.
- **Ce que la calibration a réellement fait** : (a) le seuil modéré passe de 30 à 40, si bien que S1 « appareil inconnu » seul (30) ne sollicite plus ; (b) S4 « déplacement impossible » et S9 « navigateur ou système nouveau » passent à **0** et S3 « pays inhabituel » de 25 à 13. Le diagnostic sur la graine 101 montre d'où venaient les fausses alertes de la politique de départ : S1 seul (A1, B1) ; S2 + S3 (voyageur B3a, 35 ≥ 30) ; S2 + S3 + S4 (VPN B3b). Mettre S4 à 0 revient à **éteindre** le signal de déplacement impossible parce que, dans ce générateur, il ne sert qu'aux légitimes en voyage : sur un vrai attaquant itinérant, ce serait une perte de protection que ce banc ne peut pas voir.

## Évaluation : population de référence, 30 % d'adresses listées (cinq graines cumulées)

| Mesure | C0 | C1 | C2 | C3 départ | C3 calibrée |
|---|---|---|---|---|---|
| Légitimes sollicités ou bloqués | 0,0 % | 0,0 % | 100,0 % | 4,6 % [4,2 ; 5,0] (559/12 230) | 0,0 % (1/12 230) |
| Légitimes bloqués | 0 | 0 | 0 | 0 | 0 |
| Sollicitations pour 100 connexions | 0 | 0 | 100 | 4,6 | 0,0 |
| Attaques réussies | 100,0 % (767/767) | 88,7 % [86,2 ; 90,7] | 0,0 % [0,0 ; 0,5] | 9,8 % [7,9 ; 12,1] (75/767) | 9,8 % [7,9 ; 12,1] (75/767) |
| Campagnes compromises | 100 % | 86,7 % | 0 % | 11,5 % (75/654) | 11,5 % (75/654) |
| Précision | n/a | 100 % (87/87) | 5,9 % | 55,3 % (692/1 251) | 99,9 % (692/693) |

Par graine (min ; max), attaques réussies : départ et calibrée 9,4 % ; 10,1 %. Légitimes sollicités : départ 4,3 % ; 5,2 % ; calibrée 0,0 % ; 0,0 %.

Par scénario, C3 calibrée (tentatives, alertées, réussies) : légitimes A1 10 443 / 0 / 10 443 ; B1 241 / 1 ; B2 879 / 0 ; B3a 181 / 0 ; B3b 98 / 0 ; B4 388 / 0. Attaques C1 100 / 100 / **0** ; C2 142 / 142 / **0** ; C3 300 / 300 / **0** ; C4a 150 / 150 / **0** ; **C4b 75 / 0 / 75**.

Sans adresse d'attaque listée (0 %) : les chiffres de réussite, de sollicitation et de précision sont **identiques** ; seul le nombre de blocages des attaques baisse (C1 25 → 0, C3 82 → 0 : le blocage exige le signal de réputation, voir [[ADR-004 Politique de risque et mode dégradé]]).

## Hors distribution : population « nomades » (plus d'appareils neufs, de voyages, de VPN, de nuits, de cookies perdus)

| | C1 | C3 départ | C3 calibrée |
|---|---|---|---|
| Légitimes sollicités ou bloqués | 0,0 % (2/12 642) | **10,2 %** [9,7 ; 10,7] | 0,1 % (7/12 642) |
| Légitimes bloqués | 2 (0,016 %) | 0 | 0 |
| Attaques réussies | 87,8 % | 9,4 % (72/763) | 9,8 % (75/763) |
| Précision | 97,9 % | 34,9 % | 99,0 % |

## Sensibilité de la politique calibrée (référence, 30 % listées, un paramètre à la fois)

| Variante | Légitimes sollicités | Attaques réussies |
|---|---|---|
| politique calibrée | 0,0 % | 9,8 % |
| S1 × 0,5 | 0,0 % | **45,5 %** |
| S2 × 0,5 | 0,0 % | **31,9 %** |
| seuil modéré + 10 | 0,0 % | **31,9 %** |
| S1 × 1,5 | **3,3 %** | 9,8 % |
| seuil modéré − 10 | **3,4 %** | 9,8 % |
| S3, S4, S5, S6, S7, S8, S9 (× 0,5 et × 1,5), seuils élevé et critique (± 10) | 0,0 à 0,1 % | 9,8 % (inchangé) |

**Lecture.** La politique calibrée repose presque entièrement sur S1 (appareil inconnu) et S2 (nouvelle IP), et sur un seuil modéré posé pile sur leur somme (40). Un diagnostic descriptif sur la graine de calibration 101 (aucune graine d'évaluation touchée) le confirme : dans C4a, les seuls signaux déclenchés sont S1 et S2, score 40, niveau modéré, **pour les deux politiques** ; la politique de départ avait 10 points de marge (seuil 30), la calibrée n'en a aucune. À l'inverse, la politique de départ était elle aussi sur un bord : S1 seul vaut 30 pour un seuil de 30, d'où ses 4,6 % de fausses alertes. Les poids de S3 à S9 ne comptent pas sur ces données : la politique n'est pas « testée » sur eux, ce n'est pas la preuve qu'ils sont inutiles.

## Attentes pré-enregistrées contre résultats

| ID | Attendu | Résultat | Verdict |
|---|---|---|---|
| A1 | adaptatif sollicite moins de 10 % des légitimes | départ 4,6 %, calibrée 0,0 % (référence). Nomades : départ 10,2 % | **confirmée** en référence ; **dépassée de peu** en nomades pour la politique de départ |
| A2 | 5 à 20 % d'attaques réussies, moins que C0 et C1 | 9,8 % contre 100 % et 88,7 % | **confirmée** |
| A3 | C4b passe presque toujours | 75/75 | **confirmée** |
| A4 | C3 presque toujours arrêté | 0 réussie sur 300 | **confirmée** |
| A5 | la calibration améliore peu (< 3 points d'attaques réussies) | 0,0 point ; mais −4,6 points de légitimes sollicités | **confirmée à la lettre**, mais l'attente était mal posée : elle ignorait l'effet principal de la calibration |
| A6 | < 0,5 % de légitimes bloqués ; C1 en bloque quelques-uns | adaptatif 0 ; C1 : 0/12 230 en référence, 2/12 642 en nomades | **confirmée** pour l'adaptatif ; **réfutée** pour C1 en référence |
| A7 | sans adresse listée, au plus 5 points d'attaques réussies en plus | 0,0 point | **confirmée** (mais les blocages disparaissent) |
| A8 | moteur médiane < 20 ms, p95 < 50 ms ; surcoût du parcours < 150 ms | voir ci-dessous | **confirmée** |

## Rejeu réel (graine 201, API HTTP et PostgreSQL réels)

| Politique | Tentatives | Différences avec le rejeu hors ligne | Moteur, côté serveur (médiane ; p95) | Aller-retour HTTP (médiane ; p95) |
|---|---|---|---|---|
| départ | 10 180 (7 911 évaluations) | **0** | 3,63 ms ; 5,66 ms | 5,26 ms ; 8,23 ms |
| calibrée | 10 180 (7 911 évaluations) | **0** | 3,26 ms ; 4,57 ms | 4,78 ms ; 6,72 ms |

Les 25 tests d'API et de parité (mémoire / PostgreSQL) passent sur l'image reconstruite.

## Temps de connexion de bout en bout (Keycloak, 100 mesures après 10 de chauffe, mesurées en alternance)

| Parcours | Médiane | p95 |
|---|---|---|
| standard (mot de passe seul) | 45,2 ms | 55,9 ms |
| adaptatif, niveau fixé, sans moteur | 54,4 ms | 68,4 ms |
| adaptatif avec le moteur | 62,7 ms | 90,4 ms |

Surcoût médian du moteur : 8,5 ms (contre le niveau fixé) ; 17,5 ms (contre le standard). Limites : contexte familier seulement (niveau faible, pas de second facteur), sans navigateur ni JavaScript, un seul poste. Le coût d'une sollicitation côté utilisateur n'est **pas mesuré** (hypothèse de 15 s dans les notes, sans mesure derrière).

## Écarts au pré-enregistrement

1. `simulator/metrics.py` a reçu la fonction `pool` (cumul de graines) après la rédaction du pré-enregistrement ; `summarize` est inchangé et `pool` est testée contre le résumé de l'union des jeux. Empreinte du groupe « rejeu, mesures, exécution, live » : pré-enregistrée `9da50883…` ; au lancement de l'évaluation `23d6b9e1…` (celle de `evaluation.json`) ; finale `e65a1fac…`.
2. Entre l'évaluation et l'état final, `simulator/live.py` a reçu la variable `RISK_ENGINE_PORT` (port du moteur interrogé) et `scripts/live_replay.sh` un troisième argument, pour rejouer avec la politique calibrée sur un second moteur (port 8001, arrêté ensuite). Aucune décision de l'évaluation hors ligne n'en dépend.
3. `calibrate.py` et `evaluate.py` n'avaient pas d'empreinte au pré-enregistrement (ils y sont décrits, pas figés) : `34aff69c…`. Le générateur (`fdd3b232…`), le cœur du moteur (`2fef8785…`), la politique de départ (`dc7719f4…`) et les tables (`eae116e1…`) n'ont pas changé.
4. Après avoir vu les résultats, un diagnostic descriptif a été lancé sur la graine de **calibration** 101 pour comprendre pourquoi C4a est arrêté. Il ne règle rien et n'a pas modifié la politique.
5. Les mesures de temps de connexion lancées dans WSL utilisent Python 3.14.4, la simulation Python 3.14.7 : sans effet attendu sur les mesures, non vérifié.

## Limites

- Générateur et signaux viennent du même auteur ; les attaques de la classe C1 à C3 sont celles que ces signaux savent voir. Le résultat 0 % d'attaques réussies hors C4b est donc **attendu**, pas surprenant, et ne se transpose pas à un attaquant réel.
- La population « nomades » est générée par le même code avec d'autres paramètres : c'est un test de sensibilité du générateur, pas une validation externe.
- La précision dépend de la prévalence d'attaque du jeu (5,9 % ici, voir [[Protocole d'évaluation]]).
- Pas de WebAuthn, pas de cas d'usage mobile, pas de réseau réel, une seule machine.
- Une seule graine rejouée par l'API réelle (comme pré-enregistré).

## Interprétation

1. **Le score adaptatif tient sa promesse sur ce banc** : presque autant de protection que le second facteur systématique contre les attaques que le contexte distingue, avec 0 à 5 % de sollicitations au lieu de 100 %. La promesse ne dépasse pas le banc.
2. **Le plafond est conceptuel.** Un cookie volé sur la même adresse ne se distingue pas d'une session normale ; seule une protection de la session (lien avec l'appareil, durée courte, réévaluation en cours de session) le traiterait. C'est un résultat attendu, pas un échec du moteur.
3. **La calibration est utile pour réduire les fausses alertes, dangereuse si on la prend pour une optimisation.** Elle a exploité un plateau, s'est posée pile sur une valeur de seuil et a éteint des signaux que le générateur n'exploite pas contre les attaques. Sur de vraies données il faudrait des marges et un critère qui les récompense (par exemple pénaliser un score d'attaque situé à moins de 10 points du seuil). **Aucune des deux politiques n'est recommandée « en production »** : la politique de départ a une marge de 10 points sur C4a mais sollicite davantage (4,6 % à 10,2 %) et son S1 seul est lui aussi sur le seuil.
4. **Les poids restent des hypothèses.** Ce que la campagne apporte, c'est la mesure de leur sensibilité, pas leur justification.
