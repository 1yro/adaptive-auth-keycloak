# Scénarios et jeux de données (phase 9)

Version **scenarios-v1**, figée le 2026-12-01. Protocole : [[Protocole d'évaluation]] ; moteur : [[Moteur de risque]] ; résultats : [[Résultats]] (aucun pour l'instant). Code : `simulator/`.

## Principe

Un jeu est un fichier de tentatives de connexion ordonnées dans le temps, **étiquetées** (légitime ou attaque, scénario, campagne). Il est produit **sans appeler le moteur** : il ne dépend donc d'aucune politique et peut être figé avant tout réglage. Le rejeu applique ensuite chaque configuration (C0 à C3) à ces tentatives.

Tout l'aléa vient d'une graine, avec le seul `random.Random.random()` de Python, de sorte qu'un jeu est identique d'une version de Python à l'autre. Les dates partent d'un lundi fixe (2026-03-02), jamais de l'horloge.

## Population et scénarios légitimes

200 comptes par défaut ; 30 jours d'**échauffement** (l'historique se construit par le rejeu lui-même) puis 14 jours de **test** (les seuls mesurés). Chaque compte a un pays (FR 50 %, US 30 %, JP 20 %), une adresse de domicile et une de travail, un ordinateur principal et le plus souvent un téléphone, deux heures d'habitude et un rythme de 0,4 à 2 connexions par jour (moins le week-end).

| ID | Scénario | Construction |
|---|---|---|
| A1 | Habituel | Appareil, adresse et heure habituels ; 1,5 % de cookies d'appareil perdus |
| B1 | Nouvel appareil | Appareil jamais vu, adresses habituelles |
| B2 | Nouvelle adresse, même pays | Appareil habituel, adresse neuve du pays |
| B3a | Voyage | Autre pays après au moins 10 h de calme, puis 1 à 3 jours sur place |
| B3b | VPN | Autre pays 20 min à 3 h après une connexion locale : déplacement impossible **légitime** |
| B4 | Nuit | 1 h à 4 h locales ; fautes de frappe plus fréquentes |
| — | Fautes de frappe | 5 % des connexions (40 % en B4) précédées de 1 ou 2 échecs |

## Attaques (phase de test seulement)

| ID | Campagnes | Construction |
|---|---|---|
| C1 | 20 | Force brute : 25 à 60 essais d'un compte, un toutes les 0,5 à 3 s, le dernier correct |
| C2 | 6 | Credential stuffing : 120 comptes dont 15 % inexistants, un essai chacun, 4 % de mots de passe réutilisés |
| C3 | 60 | Mot de passe volé, contexte nouveau : autre pays, autre agent, heure quelconque |
| C4a | 30 | Contexte **imité** : même pays, même navigateur, heure d'habitude, adresse différente |
| C4b | 15 | Cookie d'appareil **volé** et même adresse que la victime (cas que ce score ne peut pas voir) |

C5x (rejeu de jeton, détournement de session) n'est pas dans les jeux : ce n'est pas le rôle du score. Il est couvert par les tests de la phase 6 ([[Sécurité des comptes et des sessions]]).

## Hypothèses de modélisation (à citer avec les résultats)

- Le propriétaire a toujours son second facteur et le saisit sans erreur ; l'attaquant ne l'a **jamais**.
- Une tentative au mot de passe erroné est arrêtée par le mot de passe : elle n'est jamais évaluée.
- Une partie des adresses d'attaque (30 % par défaut, paramètre `--listed-fraction`) figure dans la liste de réputation. **Cette liste est écrite par le même auteur que les attaques** : elle gonfle la détection du signal S8. Les résultats doivent être donnés aussi avec 0 %.
- C1 reproduit les paramètres documentés de la détection de force brute de Keycloak (10 échecs, attente de 60 s par tranche, 900 s au plus, verrouillage rapide, remise à zéro après 12 h), pas son code.
- Le coût d'une sollicitation (15 s) est une **hypothèse** sans mesure.
- Les utilisateurs ne ressemblent à aucune population réelle : les taux ne se généralisent pas.

## Graines et discipline

Fichier `simulator/seeds.json` : développement `0`, calibration `101` à `103`, évaluation `201` à `205`. Les poids et seuils ne se règlent **que** sur la calibration ; l'évaluation n'est lancée qu'une fois la politique figée. Toute modification de `simulator/spec.py`, `rng.py` ou `generate.py` change la version et invalide les résultats antérieurs : le manifeste de chaque jeu contient l'empreinte du générateur et celle des données.

## Vérifications exécutées (2026-12-01)

| Contrôle | Résultat |
|---|---|
| Tests du simulateur (aléa, génération, rejeu, mesures, invariants de la chaîne) | 100 réussis |
| Défauts volontaires dans le simulateur (20) | 20 détectés, après renforcement de deux tests qui laissaient passer un défaut |
| Empreinte de référence d'un petit jeu | Fixée dans un test : le générateur ne peut plus changer en silence |
| Mêmes graine et paramètres | Fichiers identiques octet pour octet, y compris les sorties du rejeu |
| Parité du moteur : stockage en mémoire et PostgreSQL | Mêmes décisions sur la même suite ; 3 défauts volontaires détectés |
| Durée du jeu complet (200 comptes, 4 configurations) | environ 27 s |

Sur la graine de développement, la chaîne se comporte comme attendu : C0 laisse passer toutes les attaques, C2 les arrête toutes en sollicitant chaque connexion légitime, C3 sollicite bien moins que C2. Ces chiffres n'ont servi qu'à contrôler la chaîne : **ils ne sont pas des résultats** et aucun réglage n'en découle.

## Commandes

```bash
python -m simulator.run --seed 0 --out simulator/out/dev0 --report   # jeu, rejeu C0 à C3, tableau de mesures
python -m unittest discover -s simulator/tests -t .                   # tests du simulateur
docker compose exec -T risk-engine python -m unittest integration.test_store_parity -v
```

## Limites

- Un seul modèle de comportement, écrit par l'auteur du moteur : voir « Circularité » dans le protocole.
- Pas de réévaluation en cours de session, pas de rafales concurrentes, pas de latence.
- B3b engendre aussi des faux positifs voulus (déplacement impossible légitime) ; C4b est invisible par construction : ces deux cas bornent honnêtement le score.
- Les sorties du rejeu se mesurent par tentative ; le protocole précise l'unité retenue.
