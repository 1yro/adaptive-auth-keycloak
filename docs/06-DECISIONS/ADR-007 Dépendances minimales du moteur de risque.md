# ADR-007 Dépendances minimales du moteur de risque

- Statut : **Acceptée** par l'étudiant (2026-12-01)
- Contexte : [[ADR-002 Python pour le moteur de risque]] retient Python et FastAPI ; la note [[Docker et PostgreSQL]] annonçait Alembic.
- Décision :
  - le cœur de décision n'utilise que la bibliothèque standard ; FastAPI, uvicorn, psycopg et son pool ne servent qu'à l'API et au stockage ;
  - migrations par fichiers SQL numérotés et un exécuteur d'une trentaine de lignes, au lieu d'Alembic ;
  - politique en JSON validé, au lieu de YAML.
- Raisons : le cœur se teste sans rien installer et se rejoue sans base ni Keycloak, ce qui sert l'évaluation reproductible ; Alembic imposerait SQLAlchemy pour quatre tables ; YAML imposerait une dépendance de plus.
- Conséquences : pas de génération automatique de migrations ni de retour arrière ; tout changement de schéma s'écrit à la main dans un nouveau fichier.
- À revoir si : le schéma devient volumineux ou si des retours arrière sont nécessaires.
