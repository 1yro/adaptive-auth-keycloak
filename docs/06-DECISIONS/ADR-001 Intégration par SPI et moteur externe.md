# ADR-001 Intégration par SPI et moteur externe

- Statut : **Acceptée** par l'étudiant (2026-12-01) ; faisabilité à confirmer à l'exécution
- Contexte : adapter le flux de connexion au risque ; aucune fonction native de ce type relevée.
- Décision : extensions Java minces dans Keycloak (Authenticator, condition, Event Listener) appelant un moteur HTTP séparé.
- Alternatives : voir le tableau de [[Architecture cible]].
- Conséquences : moteur testable seul ; dépendance à une API interne ; un appel réseau à sécuriser et à traiter en cas de panne.
- À revoir si : le prototype de phase 5 échoue à l'exécution (repli sur l'option B ou C).
