# OIDC et OAuth 2.0

## À savoir expliquer

- **OAuth 2.0** : délégation d'autorisation. Un client obtient un jeton d'accès pour appeler une ressource. Il ne prouve pas à lui seul l'identité de l'utilisateur.
- **OpenID Connect** : couche d'identité au-dessus d'OAuth 2.0. L'**ID Token** (JWT signé) décrit l'authentification.
- **PKCE** : lie le code d'autorisation au client qui l'a demandé ; un code intercepté devient inutilisable.
- **state** protège du CSRF sur la redirection ; **nonce** lie l'ID Token à la demande.
- **acr** : niveau d'authentification atteint ; sert au step-up.

## Profil retenu pour la démonstration (proposé)

| Sujet | Choix |
|---|---|
| Flux | Authorization Code + PKCE S256 |
| Client | Confidentiel, côté serveur ; jetons jamais exposés au navigateur |
| Flux interdits | Implicit, mot de passe (Direct access grants) |
| URI de redirection | Exactes, sans joker |
| Jeton d'accès | Durée courte (5 min, hypothèse) |
| Jeton de rafraîchissement | Rotation (« Revoke Refresh Token ») |
| Validation | Signature, `iss`, `aud`, `exp`, `nonce` |
| Option avancée | DPoP contre le rejeu de jetons |

Référence de sécurité : RFC 9700 (janvier 2025). Voir [[Modèle de menaces]].
