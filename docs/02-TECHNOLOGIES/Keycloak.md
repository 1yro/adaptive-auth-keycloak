# Keycloak

Faits relevés le 2026-12-01 dans la documentation officielle et les sources (voir [[Références]]). Le démarrage de 26.8.2 avec PostgreSQL et le prototype d'extensions ont été exécutés ; les points non repris dans les constats en fin de note restent issus de la documentation.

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

## Constats du prototype (exécutés le 2026-12-01)

Détails dans [[Prototype des extensions Keycloak]].

- `LOGIN_ERROR` est bien émis sur mot de passe faux, avec l'adresse cliente.
- L'adresse vue est celle de la passerelle Docker (172.18.0.1) : à traiter avant tout signal d'IP.
- Un compte sans second facteur se voit proposer un enrôlement TOTP : l'étape `adaptive-require-second-factor` est indispensable.
- Le cookie d'appareil est posé avant la fin des actions requises : ne pas lui faire confiance avant la réussite complète.
- Deux échecs en moins d'une seconde verrouillent le compte 60 s.

Phase 8 ([[Intégration Keycloak et moteur de risque]]) :

- Avec `KC_PROXY_HEADERS=xforwarded` et `KC_PROXY_TRUSTED_ADDRESSES` limité à la passerelle, Keycloak lit l'adresse de `X-Forwarded-For` ; une adresse **publique** ainsi annoncée fait exiger HTTPS par un realm en `sslRequired: external`.
- `session.getAttribute` / `setAttribute` portent une valeur d'une étape du flux jusqu'à l'écouteur d'événements, dans la même requête.
- Le client HTTP du JDK 21 suffit pour appeler le moteur ; `JsonSerialization` de Keycloak sert à lire et écrire le JSON, sans dépendance de plus.
- Les événements d'un utilisateur inconnu (`user_not_found`) portent bien le nom saisi dans `details.username`.
