# Python et Java pour la décision de risque

| Critère | Python (service FastAPI) | Java (dans une SPI) |
|---|---|---|
| Intégration Keycloak | Par HTTP, SPI Java quand même nécessaire | Directe |
| Latence | Un appel réseau local | Aucun appel |
| Tests unitaires | Simples (pytest) | Plus lourds avec les objets Keycloak |
| Rejeu de jeux de données | Immédiat, sans Keycloak | Demande un découplage supplémentaire |
| Analyse des résultats | Écosystème adapté | Moins pratique |
| Couplage à l'API interne | Limité à la SPI mince | Toute la logique exposée aux ruptures |
| Exploitation | Un service et un langage de plus | Un seul artefact |
| Nouveaux risques | Panne réseau, API interne à protéger | Erreur affectant Keycloak |

**Recommandation** : Python pour le moteur, Java uniquement pour l'adaptation à Keycloak. Le critère décisif est la capacité à évaluer le moteur seul et de façon reproductible. Voir [[ADR-002 Python pour le moteur de risque]].

La latence réelle est à mesurer ; aucune valeur n'est connue.
