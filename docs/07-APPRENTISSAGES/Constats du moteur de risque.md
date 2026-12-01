# Constats du moteur de risque (phase 7)

Réalisé le 2026-12-01. Spécification : [[Moteur de risque]]. Contrat : [[Architecture cible]]. Décision sur les dépendances : [[ADR-007 Dépendances minimales du moteur de risque]].

## Ce qui existe

`risk-engine/` : cœur en bibliothèque standard (politique, signaux S1 à S9, décision, pseudonymisation, géolocalisation, réputation, User-Agent, historique en mémoire), puis API FastAPI, historique PostgreSQL, migrations SQL, Dockerfile. Service Compose sans port publié, système de fichiers en lecture seule, utilisateur non privilégié, capacités retirées.

## Vérifications exécutées

| Suite | Résultat |
|---|---|
| Tests unitaires du cœur (poste hôte, Python 3.14, puis conteneur, Python 3.13) | 126 réussis |
| Tests d'API et de base, dans le conteneur | 22 réussis |
| Test de fumée de la pile | tous réussis, dont moteur sain, 401 sans jeton, aucun port publié |
| Persistance | historique intact après redémarrage du conteneur du moteur |

**Mutations** : un défaut est introduit volontairement dans une copie du code, puis les tests doivent échouer.

- Cœur (12 défauts : signaux inversés, bornes décalées, plafond à 100 retiré, plancher de démarrage à froid retiré, règle de blocage sans indice d'attaque, séparation des domaines du pseudonyme retirée, etc.) : **12 détectés**.
- API et base (6 défauts : authentification retirée, limite de corps retirée, champs inconnus acceptés, compte stocké en clair, appareil révoqué encore connu, purge sans effet) : **6 détectés**. Un septième défaut n'a pas pu être appliqué (motif introuvable) et a été remplacé par le sixième.

## Erreurs rencontrées

| Symptôme | Cause | Solution |
|---|---|---|
| Deux tests du moteur en échec au premier essai | Erreurs dans les tests : un cas de plancher devenait critique par ses propres poids ; un scénario de voyage placé 26 h après la dernière connexion | Corriger les scénarios, pas le code |
| `docker cp` refusé | Système de fichiers du conteneur en lecture seule | Copier par l'entrée standard (`sh -c 'cat > fichier'`) |
| Script de test arrêté après `smoke_test.sh` | Le script lit l'entrée standard et consomme la suite | Rediriger `< /dev/null` |

## Limites

- Les poids et seuils sont des hypothèses ; aucune mesure de faux positifs ni de latence n'a été faite (phase 10).
- Géolocalisation et réputation sont synthétiques.
- Le moteur n'est appelé par personne : l'intégration avec Keycloak, l'adresse cliente réelle et le cookie d'appareil restent à faire (phase 8).
- Une valeur de `evaluated_in_ms` a été observée (de l'ordre de 10 ms sur une requête) : ce n'est pas une mesure de performance.

## Commandes validées

```bash
python3 -m unittest discover -s risk-engine/tests -t risk-engine          # cœur, sans installation
docker compose up -d --build --wait
docker compose exec -T risk-engine python -m unittest discover -s integration -t . -v
```
