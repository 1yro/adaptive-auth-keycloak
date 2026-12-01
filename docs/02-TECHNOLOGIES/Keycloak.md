# Keycloak

Faits relevés le 2026-12-01 dans la documentation officielle et les sources (voir [[Références]]). Seul le démarrage de 26.8.2 avec PostgreSQL a été exécuté ; les comportements ci-dessous restent à éprouver.

## Versions

- Version utilisée : **26.8.2**, image `quay.io/keycloak/keycloak:26.8.2` (démarrage vérifié).
- Java pris en charge : 17, 21, 25. Image officielle : OpenJDK 21.
- PostgreSQL pris en charge : 14 à 18.

## Extensions (SPI)

- L'API d'authentification est **interne** : elle peut changer sans préavis à chaque version.
- `Authenticator` : `authenticate`, `action`, `requiresUser`, `configuredFor`, `setRequiredActions`, plus une `AuthenticatorFactory`.
- `ConditionalAuthenticator` : `boolean matchCondition(AuthenticationFlowContext)`.
- Enregistrement : `META-INF/services/org.keycloak.authentication.AuthenticatorFactory`.
- Déploiement : JAR dans `/opt/keycloak/providers/`, puis `kc.sh build` ; image multi-étapes et `start --optimized` pour un mode proche production.
- Données entre étapes : `AuthenticationSessionModel.setAuthNote / getAuthNote`.
- Échecs de connexion : `session.loginFailures().getUserLoginFailure(realm, userId)`.
- Événements : `EventListenerProvider.onEvent(Event)` ; `Event.getIpAddress()`.
- Cookie : l'exemple officiel utilise `setCookieIfAbsent` (avec `secure(false)`, à ne pas reproduire).

## Natif utile

- Sous-flux conditionnels et conditions intégrées (rôle, facteur configuré, attribut, LoA, etc.).
- Step-up par ACR/LoA (`acr_values`, `claims`).
- TOTP/HOTP, WebAuthn, passkeys, codes de récupération.
- DPoP et politiques de clients.

Aucune authentification fondée sur le risque native n'a été relevée dans les pages consultées (lecture partielle : à confirmer).

## Protection contre la force brute

- **Désactivée par défaut.** Modes : verrouillage temporaire, permanent, ou mixte.
- Défauts : 30 échecs ; incrément 1 min ; attente maximale 15 min ; réinitialisation 12 h.
- Compte **par utilisateur** (mot de passe, OTP, codes de récupération) ; pas de verrouillage par IP documenté : insuffisant contre le credential stuffing.
- Risque documenté de déni de service par verrouillage de comptes.

## Reproductibilité

`--import-realm` importe les fichiers de `/opt/keycloak/data/import` (realms existants ignorés) ; substitution `${VARIABLE}` possible : aucun secret dans le JSON versionné.

## Mémoire

Limite de conteneur recommandée : au moins 750 Mo ; 2 Go pour une petite production.

## À vérifier au prototype

- Émission de `LOGIN_ERROR` sur mot de passe faux.
- Pose du cookie d'appareil après la MFA.
- Méthode d'accès à l'IP distante (`context.getConnection()`).
- Comportement d'un sous-flux MFA pour un utilisateur sans second facteur (risque d'enrôlement forcé par l'attaquant).
- Options PKCE et paramètres de force brute dans l'export de realm.
