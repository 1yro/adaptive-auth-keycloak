# Sécurité des comptes et des sessions (phase 6)

Exécuté le 2026-12-01 sur le realm `adaptive` de développement. Menaces visées : [[Modèle de menaces]] ; exigences : [[Exigences de sécurité]] ; contexte : [[Prototype des extensions Keycloak]].

## Ce qui est vérifié

| Sujet | Test | Constat |
|---|---|---|
| Réglages du realm | `test_realm_settings_match_the_design` | Durées, rotation, force brute, OTP, SSL et politique du realm identiques à la conception |
| Longueur du mot de passe | 14 caractères refusés, 15 acceptés | Message : « Invalid password: minimum length 15. » |
| Mot de passe égal à l'identifiant | refusé (nom de 15 caractères ou plus) | La règle `notUsername` s'applique |
| Stockage | lecture des identifiants par l'administration | Hachage **argon2** ; le mot de passe n'apparaît pas |
| Jeton d'accès | durée de 3 s imposée temporairement | Actif avant, inactif après ; l'endpoint userinfo répond 401 |
| Code d'autorisation | durée de 3 s imposée temporairement | Échange refusé après expiration |
| Durées dans la réponse de jeton | `expires_in` ≤ 300, `refresh_expires_in` ≤ 1800 | Réglages effectifs |
| Fermeture des sessions par l'administrateur | refresh token rejoué | Refusé ; le jeton d'accès est aussi inactif à l'introspection |
| Déconnexion par l'utilisateur | refresh token rejoué | Refusé |
| Compte désactivé | refresh token rejoué, nouvelle connexion | Refusés |
| Enrôlement TOTP | code faux, puis code juste | Aucun facteur créé avec un mauvais code ; ensuite le second facteur est exigé |
| Cookies | session et identité | `AUTH_SESSION_ID` et `KEYCLOAK_IDENTITY` sont `HttpOnly` |
| Formulaire de connexion | `session_code` falsifié ; formulaire rejoué | Refusés (le rejeu renvoie `authentication_expired`, jamais un second code) |

Contrôles négatifs : politique de mot de passe ramenée à 8 caractères, rotation des refresh tokens retirée, code TOTP rendu réutilisable, force brute désactivée : les tests concernés échouent, puis les réglages ont été restaurés.

## Anomalie corrigée

L'introspection d'un jeton valide renvoyait `active: false` : le jeton d'accès n'avait pas d'audience, et Keycloak ne l'accepte alors pas pour le client qui l'introspecte (événement `INTROSPECT_TOKEN_ERROR`). Un mapper d'audience a été ajouté au client `demo-app` dans le realm ; c'est aussi une bonne pratique (jeton limité à son destinataire). Quand une API ressource existera, l'audience devra être cette API.

## Constats et pièges

- Seule la **réponse complète** du bloc OTP (type, algorithme, chiffres, période, fenêtre, compteur, réutilisation) modifie la politique par l'API : envoyer le seul champ `otpPolicyCodeReusable` est ignoré sans erreur.
- Un jeton d'accès déjà émis reste valide pour qui le vérifie hors ligne (signature et expiration) jusqu'à son expiration, même après fermeture de session : seule l'introspection voit la session close. À durée courte (5 minutes) en conséquence.
- Un lien de formulaire falsifié entraîne l'abandon de la tentative en cours : les tests doivent utiliser une session par essai.
- Une redirection vers le client peut porter une **erreur** ; un test de connexion doit chercher `code`, pas seulement la redirection.

## Limites

Non testés : expiration réelle de la session SSO (Keycloak applique une marge de deux minutes aux délais d'inactivité), durée maximale de session, WebAuthn, récupération de mot de passe (désactivée dans le realm), attaques sur le navigateur lui-même (le client de test n'exécute pas de JavaScript).

## Commande

```bash
python3 tests/e2e/test_accounts_sessions.py -v
```
