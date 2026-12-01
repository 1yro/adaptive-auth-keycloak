# Exigences de sécurité

## Points tirés de NIST SP 800-63B-4 (consulté le 2026-12-01)

- Mot de passe utilisé **seul** : au moins 15 caractères ; en MFA : au moins 8. Comme le niveau « faible » n'utilise que le mot de passe, la politique doit exiger **15 caractères**.
- Au plus 100 échecs consécutifs sur un authentificateur.
- L'e-mail est **interdit** comme canal d'authentification hors bande : pas d'OTP par e-mail.
- OTP n'est **pas** résistant au phishing.
- Les techniques adaptatives sont citées comme moyen de limitation.

## Exigences initiales

| ID | Exigence | Menaces |
|---|---|---|
| E01 | Aucun secret dans Git ; secrets propres à chaque installation | T17 |
| E02 | Politique de mots de passe : longueur ≥ 15, liste de mots de passe interdits, hachage par défaut de Keycloak vérifié | T01, T02 |
| E03 | Détection de force brute activée, verrouillage temporaire | T01, T04 |
| E04 | Profil OIDC de [[OIDC et OAuth 2.0]] | T08, T09, T10 |
| E05 | MFA enrôlée hors connexion risquée | T05, T12 |
| E06 | Événements de connexion et d'administration conservés | traçabilité |
| E07 | Dégradation sûre | T16 |
| E08 | HTTPS pour la démonstration finale ; HTTP limité au poste local en développement | T07 |

## Vie privée

- Données **synthétiques** uniquement.
- Finalité limitée à la sécurité ; collecte minimale ; pas d'empreinte avancée.
- IP pseudonymisée par HMAC pour l'historique ; pays et préfixe réseau conservés séparément. Un pseudonyme reste une donnée personnelle.
- Durée de conservation configurable (90 jours, hypothèse) et purge testée.
- La décision automatisée doit être explicable et contestable (à discuter dans le rapport, RGPD).

## Référentiels à parcourir

OWASP ASVS 5.0.0 (chapitres authentification, sessions, OAuth/OIDC), OWASP Top 10:2025 (A07 Authentication Failures), cheat sheets Authentication, Session Management et Credential Stuffing Prevention. La traçabilité exigence par exigence ASVS reste **à faire**. Voir [[Références]].
