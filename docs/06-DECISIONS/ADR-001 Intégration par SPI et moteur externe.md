# ADR-001 Intégration par SPI et moteur externe

- Statut : **Acceptée** par l'étudiant (2026-12-01) ; faisabilité confirmée par le prototype du même jour ([[Prototype des extensions Keycloak]])
- Contexte : adapter le flux de connexion au risque ; aucune fonction native de ce type relevée.
- Décision : extensions Java minces dans Keycloak (Authenticator, condition, Event Listener) appelant un moteur HTTP séparé.
- Alternatives : voir le tableau de [[Architecture cible]].
- Conséquences : moteur testable seul ; dépendance à une API interne ; un appel réseau à sécuriser et à traiter en cas de panne.
- À revoir si : une montée de version casse l'API d'authentification interne (repli sur l'option B ou C), ou si l'appel au moteur dégrade la connexion.
