# Architecture cible

Statut : **acceptée** le 2026-12-01 ([[ADR-001 Intégration par SPI et moteur externe]]). Faisabilité vérifiée sur documentation et sources Keycloak 26.8.2, puis par un prototype exécuté ([[Prototype des extensions Keycloak]]) ; l'appel au moteur reste à construire.

## Composants

```mermaid
flowchart LR
  U[Navigateur] -->|OIDC code + PKCE| KC[Keycloak + extensions Java]
  U --> APP[Application de démonstration]
  APP -->|échange de code, jetons côté serveur| KC
  KC -->|HTTP interne + jeton de service| RE[Moteur de risque Python]
  KC --> DBK[(PostgreSQL : base keycloak)]
  RE --> DBR[(PostgreSQL : base risque)]
  SIM[Simulateur de scénarios] -.->|profil de simulation seulement| KC
```

| Composant | Responsabilité | Ne fait pas |
|---|---|---|
| Keycloak | Comptes, mots de passe, sessions, jetons, MFA, application de la décision | Calculer le score |
| Extensions Java | Collecter le contexte, appeler le moteur, choisir la branche du flux | Règles métier |
| Moteur de risque | Signaux, score, niveau, historique, explication | Authentifier |
| Application démo | Client OIDC, démonstration des sessions | Stocker des mots de passe |
| Simulateur | Rejouer des scénarios étiquetés | Cibler autre chose que la pile locale |

## Flux de connexion visé

Copie du flux navigateur nommée `browser-adaptatif` :

```text
Cookie de session SSO (alternative)
Formulaire (alternative)
├─ Identifiant + mot de passe          REQUIS
├─ [SPI] Évaluation du risque          REQUIS  -> note risk.level
├─ Sous-flux conditionnel « critique » : [SPI] condition + Deny Access
├─ Sous-flux conditionnel « MFA » (modéré, élevé) : [SPI] condition + TOTP ou WebAuthn
└─ [SPI] Validation du contexte        REQUIS  -> historique, cookie d'appareil
```

La décision passe entre étapes par les notes de session d'authentification (`setAuthNote` / `getAuthNote`, vérifié dans les sources). La disposition exacte des exigences du flux est à valider au prototype.

## Trois extensions Java

1. **Authenticator « évaluation »** et **« validation »** (début et fin du parcours).
2. **ConditionalAuthenticator « niveau de risque »**.
3. **EventListenerProvider** : transmet les échecs de connexion au moteur. Indispensable, car l'authenticator placé après le mot de passe ne voit pas les mots de passe erronés. L'émission de `LOGIN_ERROR` sur mot de passe faux reste à vérifier à l'exécution.

## Contrat moteur (implémenté, voir [[Constats du moteur de risque]])

Jeton de service obligatoire (`Authorization: Bearer`), service non publié sur l'hôte, pas de documentation interactive, corps limité à 16 Kio, champs inconnus refusés.

- `POST /v1/evaluate` : `username`, `ip`, `user_agent`, `device_token`, `timestamp` (tous facultatifs) ; réponse : `level`, `score`, `signals[]` (identifiant, nom, déclenché, points, disponible, raison), `cold_start`, `floor_applied`, `policy_version`, `evaluated_in_ms`.
- `POST /v1/events` : `type` = `success` (compte obligatoire, après authentification complète) ou `failure`, mêmes champs.
- `POST /v1/devices/revoke`, `POST /v1/maintenance/purge`, `GET /v1/policy`, `GET /health` (sans jeton).
- Délai maximal côté Keycloak : 500 ms (hypothèse, à mesurer) ; échec ou réponse invalide => niveau « élevé » ([[ADR-004 Politique de risque et mode dégradé]]).

## Options d'intégration comparées

| Option | Principe | Pour | Contre | Avis |
|---|---|---|---|---|
| A. SPI + moteur externe | Extensions minces, décision HTTP | Moteur testable et rejouable seul | Réseau, deux langages | **Recommandée** |
| B. Tout en SPI Java | Score dans Keycloak | Un processus, pas de réseau | Couplage à une API interne, évaluation difficile | Repli |
| C. Step-up piloté par l'application | `acr_values` / `claims`, conditions LoA natives | Sans extension | Décision après connexion, chaque client doit l'implémenter | Complément éventuel |
| D. Réutiliser une extension existante | [[État de l'art]] | Rapide, riche | Peu de contribution propre à évaluer | Référence de comparaison |
| E. Fork de Keycloak | Modifier le cœur | Contrôle total | Non maintenable | Rejetée |

## Réseau et exposition

Seuls Keycloak et l'application démo sont publiés, sur `127.0.0.1`. L'usurpation d'IP pour les scénarios passe par un fichier Compose de simulation distinct, avec `KC_PROXY_HEADERS` et `KC_PROXY_TRUSTED_ADDRESSES` limité au simulateur (par défaut, toutes les adresses sont considérées de confiance dès que les en-têtes de proxy sont activés).

## Limites connues

- Une session SSO existante ne repasse pas par l'évaluation du risque.
- Le risque est évalué à la connexion, pas en continu.
- TOTP ne résiste pas au phishing par proxy (AiTM).
- L'API d'extension d'authentification est interne à Keycloak : chaque montée de version doit être retestée.

## Arborescence prévue

`keycloak/` (extensions, realm), `risk-engine/` (code, migrations, tests), `demo-app/`, `simulator/`, `scripts/`, `docs/`. Les dossiers sont créés quand leur code existe.
