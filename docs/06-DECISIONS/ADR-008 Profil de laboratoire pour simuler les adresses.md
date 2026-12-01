# ADR-008 Profil de laboratoire pour simuler les adresses

- Statut : **Acceptée** par l'étudiant (2026-12-01)
- Contexte : le moteur de risque s'appuie sur l'adresse de la connexion, or Keycloak ne voit que la passerelle Docker ; les simulations de la phase 9 doivent choisir l'adresse source.
- Décision : un fichier Compose séparé, `docker-compose.lab.yml`, activé par `COMPOSE_FILE` dans `.env`, qui fait croire `X-Forwarded-For` à Keycloak seulement s'il vient de la passerelle d'un sous-réseau Docker fixe (172.29.250.0/24). Le simulateur utilise des plages **privées**, afin de ne pas affaiblir le réglage HTTPS du realm.
- Alternatives : un reverse proxy dans la pile (plus réaliste, plus lourd, un composant de plus) ; désactiver HTTPS pour le realm (affaiblit un réglage de sécurité) ; adresses réelles sur plusieurs machines (non reproductible).
- Conséquences : en laboratoire, quiconque atteint le port local peut falsifier son adresse ; en production, un reverse proxy de confiance doit écraser l'en-tête et être seul listé dans `KC_PROXY_TRUSTED_ADDRESSES`. Le sous-réseau fixe peut entrer en conflit avec un réseau existant.
- À revoir si : le profil doit tourner ailleurs que sur un poste de développement.
