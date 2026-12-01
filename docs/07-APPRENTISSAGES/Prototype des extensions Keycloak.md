# Prototype des extensions Keycloak (phase 5)

Réalisé le 2026-12-01 sur Keycloak 26.8.2, poste de développement. Valide la faisabilité de [[ADR-001 Intégration par SPI et moteur externe]] : l'étape qui calculera le risque est **simulée par un niveau configuré**, le moteur n'existe pas encore. Contexte : [[Keycloak]], [[Architecture cible]].

## Ce qui existe

| Élément | Chemin |
|---|---|
| Extensions Java 21 (5 étapes et un écouteur d'événements) | `keycloak/extensions/adaptive-spi/` |
| Image Keycloak + JAR, compilé dans un conteneur Maven | `keycloak/Dockerfile` |
| Realm `adaptive` importé (client `demo-app`, comptes alice, bob, carol) | `keycloak/realm/adaptive-realm.json` |
| Flux `adaptive-browser` et client `adaptive-lab`, par l'API d'administration | `keycloak/provision_flows.py` |
| Tests de bout en bout | `tests/e2e/test_oidc.py`, `tests/e2e/test_adaptive_flow.py` |

Les flux sont créés par script et non par le JSON du realm : importer des flux personnalisés oblige à recopier tous les flux par défaut de Keycloak.

## Points « à vérifier » tranchés

| Point | Résultat |
|---|---|
| `LOGIN_ERROR` émis sur mot de passe faux | **Oui**, avec l'adresse cliente |
| Adresse cliente vue par Keycloak | `context.getConnection().getRemoteAddr()` fonctionne, mais renvoie **172.18.0.1** (passerelle Docker) pour une requête venue de l'hôte : les signaux d'IP exigent des en-têtes de proxy et une liste de proxys de confiance, ou une adresse source réelle |
| Cookie d'appareil | Posé par `setCookieIfAbsent`, `HttpOnly`, `SameSite=Lax`, `Secure` ; **posé avant la fin des actions requises** (voir plus bas) |
| Compte sans second facteur à risque modéré | **Keycloak lui fait enrôler un TOTP après le mot de passe** (page « Mobile Authenticator Setup »). L'étape `adaptive-require-second-factor` l'empêche ; sa désactivation fait échouer le test, preuve qu'elle est nécessaire |
| Options PKCE et force brute dans le JSON du realm | Prises en compte à l'import |
| Avertissement au démarrage | `KC-SERVICES0047` : SPI d'authentification interne, susceptible de changer sans préavis |

## Autres constats

- **Verrouillage rapide :** deux échecs en moins d'une seconde verrouillent le compte 60 s (« Quick Login Check »), bien avant les 10 échecs configurés. Un utilisateur qui se trompe deux fois vite est bloqué ; l'effet est aussi un moyen de déni de service ciblé.
- **Message de verrouillage :** identique à « Invalid username or password » : l'attaquant ne sait pas que le compte est verrouillé.
- **TOTP :** la clé est la valeur du secret lue comme octets UTF-8 (pas du Base32 décodé). Un code déjà utilisé est refusé.
- **Cookies :** Keycloak pose des cookies `Secure` même en HTTP local ; les navigateurs l'acceptent pour `localhost`, un client Python doit être réglé en conséquence.
- **Découverte OIDC :** elle annonce toujours `plain` et le grant `password` ; seuls les réglages du client les refusent.
- **Flux :** une session SSO existante saute tout le flux de formulaires, donc aucune réévaluation du risque.

## Erreurs rencontrées

| Symptôme | Cause | Solution |
|---|---|---|
| Compilation : méthode abstraite manquante | `ConditionalAuthenticator` ne fournit pas `requiresUser` ni `setRequiredActions` | Les implémenter |
| Test : « Restart login cookie not found » | Cookies `Secure` non renvoyés en HTTP par `http.cookiejar` | `secure_protocols` incluant `http` |
| Test : TOTP correct refusé | Code déjà consommé par un test ou une exécution précédente | Mémoriser le dernier pas de temps utilisé (fichier temporaire) |
| Test : compte verrouillé | Deux échecs rapides | Lever le verrouillage par l'API avant chaque test |
| Le script de test s'arrête après `smoke_test.sh` | Ce dernier lit l'entrée standard et consomme le script suivant | Rediriger `< /dev/null` |

## Vérifications

- `tests/e2e/test_oidc.py` : 13 tests (PKCE, redirections, code à usage unique, grant mot de passe refusé, rotation du refresh token, énumération de comptes, TOTP, verrouillage). Signature de l'ID Token vérifiée.
- `tests/e2e/test_adaptive_flow.py` : 8 tests (quatre niveaux, niveau illisible traité comme élevé, refus sans second facteur, événements).
- **Contrôles négatifs :** client affaibli (PKCE et grant mot de passe) : les 2 tests visés échouent ; garde du second facteur désactivée : le test échoue.
- Enchaînements répétés : 5 exécutions complètes réussies ; un échec initial de la suite OIDC sans historique de codes TOTP, non reproduit ensuite (cause supposée : codes consommés par une exécution antérieure).

## Limites

Le niveau de risque est fixé à la main, aucun appel au moteur. Le cookie d'appareil n'est pas enregistré côté serveur. L'adresse cliente n'est pas exploitable telle quelle. Le client d'essai n'est pas un vrai navigateur (pas de JavaScript).

## Commandes validées

```bash
docker compose up -d --build --wait
python3 scripts/reset_realm.py --yes && docker compose restart keycloak   # réimporter le realm
python3 keycloak/provision_flows.py
python3 tests/e2e/test_oidc.py -v
python3 tests/e2e/test_adaptive_flow.py -v
```
