# Modèle de menaces

Version initiale. Aucune mesure n'est encore implémentée ni testée.

**Actifs** : comptes, mots de passe, secrets TOTP, sessions et jetons, historique de connexion, politique de risque, secrets de service.

**Frontières de confiance** : navigateur / Keycloak ; Keycloak / moteur ; services / PostgreSQL ; simulateur / pile.

| ID | Menace | Mesure prévue | Test prévu | Risque résiduel |
|---|---|---|---|---|
| T01 | Force brute sur un compte | Détection Keycloak, S6 | Rafale sur compte de test | Verrouillage abusif (T04) |
| T02 | Credential stuffing | S7, MFA adaptative, limitation par IP (proxy, à étudier) | Liste synthétique multi-comptes | Attaque distribuée ; un seul essai réussi par IP |
| T03 | Password spraying | S7 | Un mot de passe sur N comptes | Attaque lente |
| T04 | Déni de service par verrouillage | Verrouillage temporaire, seuils réglés | Mesurer le blocage de la victime | Non éliminable |
| T05 | Mot de passe volé | MFA selon le risque | Connexion depuis un contexte nouveau | Attaquant imitant le contexte |
| T06 | Phishing / proxy AiTM | WebAuthn | Analyse documentée | TOTP vulnérable |
| T07 | Vol de cookie de session | HTTPS, HttpOnly, SameSite, durées courtes | Rejeu d'un cookie dans le lab | Pas de réévaluation du risque sur SSO |
| T08 | Rejeu de jetons | Rotation, durée courte, `aud` ; DPoP en option | Réutiliser un refresh token tourné | Jeton d'accès valide jusqu'à expiration |
| T09 | Interception du code, redirection ouverte | PKCE S256, URI exactes | Code sans `code_verifier`, URI modifiée | Faible si configuré |
| T10 | CSRF et login CSRF | `state`, `nonce`, SameSite, jetons CSRF applicatifs | Requête forgée | — |
| T11 | Contournement du flux adaptatif | Désactiver Direct grant ; examiner réinitialisation et inscription | Essayer chaque flux | Flux oublié |
| T12 | Enrôlement MFA par l'attaquant | Enrôlement préalable, refus si risque et aucun facteur | Compte sans facteur à risque élevé | Procédure de récupération |
| T13 | Usurpation d'IP via en-têtes | Proxys de confiance explicites | `X-Forwarded-For` forgé en profil normal | Mauvaise configuration |
| T14 | Cookie d'appareil volé ou forgé | Aléa fort, haché en base, lié au compte, expiration, révocation | Falsification, transfert de compte | Vol sur la machine |
| T15 | Empoisonnement de l'historique | Mise à jour après authentification complète | Tentatives échouées répétées | Attaquant ayant les deux facteurs |
| T16 | Moteur indisponible ou usurpé | Réseau interne, jeton de service, repli MFA | Couper le moteur | Trafic interne en clair (à documenter) |
| T17 | Fuite de secrets | `.env` ignoré, rotation, analyse avant commit | Recherche dans l'historique | Historique actuel déjà exposé |
| T18 | Données personnelles dans les journaux | Minimisation, pseudonymisation, rétention | Inspection des journaux | Pseudonyme réidentifiable |
| T19 | Énumération de comptes | Messages génériques, flux homogènes | Comparer réponses et temps | La demande de MFA ne survient qu'après un mot de passe valide |

## État des tests (2026-12-01, realm de développement)

| ID | Test exécuté | Résultat |
|---|---|---|
| T01 | Échecs répétés sur carol | Verrouillage dès le 2e échec rapide ; message inchangé |
| T08 | Refresh token rejoué après rotation | Refusé |
| T09 | Échange sans ou avec mauvais `code_verifier` ; requête sans PKCE ou en `plain` ; `redirect_uri` modifiée | Refusés |
| T11 | Grant « mot de passe » sur `demo-app` | Refusé (flux de réinitialisation et d'inscription désactivés dans le realm, non testés) |
| T12 | Compte sans second facteur à risque modéré | Enrôlement proposé par défaut ; refusé avec l'étape ajoutée |
| T13 | Adresse cliente vue par Keycloak | Passerelle Docker sans réglage ; avec le profil de laboratoire ([[ADR-008 Profil de laboratoire pour simuler les adresses]]), `X-Forwarded-For` n'est cru que depuis la passerelle ; un en-tête falsifié depuis un autre conteneur est ignoré ([[Intégration Keycloak et moteur de risque]]) |
| T14 | Cookie d'appareil | Posé avant la fin des actions requises mais sans valeur seul : enregistré par le moteur à la connexion complète ; absent si le second facteur échoue ou à risque élevé ; lié au compte (le jeton d'un autre compte est inconnu) |
| T16 | Niveau de risque illisible ; moteur arrêté ; moteur figé | Traités comme élevé : second facteur exigé, jamais l'accès simple ; le délai de 500 ms coupe un moteur figé |
| T02 | Échecs sur plusieurs comptes depuis une adresse (credential stuffing simulé) | Refus même avec le bon mot de passe (signal S7 seul, adresse non listée) |
| — | Adresse listée comme abusive | Refus (signal S8 seul) |
| T15 | Historique | Seules les connexions complètes y entrent (écouteur sur `LOGIN`) ; appareil non mémorisé à risque élevé |
| T19 | Mot de passe faux pour compte existant ou non | Pages identiques |
| — | Rejeu d'un code TOTP | Refusé |
| T07 | Cookies de session ; formulaire falsifié ou rejoué | `HttpOnly` sur les cookies d'identité et de session ; `session_code` falsifié et formulaire rejoué refusés ([[Sécurité des comptes et des sessions]]) |
| T08 | Jeton d'accès après fermeture de session | Inactif à l'introspection ; valable hors ligne jusqu'à son expiration (5 min) |
| T12 | Enrôlement TOTP avec un mauvais code | Aucun facteur créé |
| — | Expiration du code et du jeton d'accès, fermeture de session, compte désactivé | Respectées |
| — | Mots de passe : longueur 15, hachage | Politique appliquée, argon2 |

Les autres lignes ne sont pas testées. Détails : [[Prototype des extensions Keycloak]].

Voir [[Exigences de sécurité]] et [[Moteur de risque]].
