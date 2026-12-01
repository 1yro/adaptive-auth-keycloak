---
paths:
  - "keycloak/**"
  - "risk-engine/**"
  - "demo-app/**"
  - "simulator/**"
  - "docker-compose*.yml"
  - ".env.example"
---

# Règles de sécurité pour le code et la configuration

- Secrets : variables d'environnement obligatoires, sans valeur par défaut utilisable ; `.env.example` ne contient que des marqueurs.
- Ports publiés liés à `127.0.0.1`. Le moteur de risque et PostgreSQL ne sont pas publiés.
- Dégradation sûre : moteur indisponible ou réponse invalide => MFA exigée, jamais accès simple (ADR-004).
- Toute entrée (IP, user-agent, cookie, réponse HTTP) est non fiable : valider, borner la taille, ne pas l'interpréter.
- `X-Forwarded-For` n'est pris en compte qu'avec une liste de proxys de confiance explicite.
- Journaux : jamais de mot de passe, code OTP, jeton ou cookie. Minimiser les données personnelles.
- Pas de grant « Direct access » (mot de passe) sur les clients OIDC : il contourne le flux navigateur.
- Chaque signal de risque a un test unitaire, y compris ses cas limites et les données absentes.
- Images et dépendances : version épinglée et vérifiée.

Référence : `docs/04-SECURITE/Modèle de menaces.md`.
