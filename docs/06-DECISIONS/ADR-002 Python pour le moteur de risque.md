# ADR-002 Python pour le moteur de risque

- Statut : **Acceptée** par l'étudiant (2026-12-01)
- Décision : Python avec FastAPI, exécuté en conteneur ; tests avec pytest.
- Raisons et comparaison : [[Python et Java]].
- Conséquences : deux langages à maintenir ; latence réseau à mesurer ; versions à vérifier et épingler en phase 7.
- À revoir si : la latence mesurée dégrade nettement la connexion.
