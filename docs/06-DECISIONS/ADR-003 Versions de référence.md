# ADR-003 Versions de référence

- Statut : **Acceptée** par l'étudiant (2026-12-01) ; appliquée au Compose (PostgreSQL 16.16)
- Keycloak : passer de 26.0 à **26.8.2**. Motifs : version courante, correctifs de sécurité publiés dans les versions 26.x récentes (dont 26.7.2), documentation consultée correspondante.
- Java des extensions : **21**, aligné sur l'image officielle ; compilation en conteneur car le JDK local (27) n'est pas dans la liste prise en charge.
- PostgreSQL : **16** conservé.
- Conséquence : la montée de version est faite avant tout développement ; aucune donnée existante sur la machine auditée (Docker absent). Si un volume existe ailleurs, le sauvegarder d'abord.
- Confirmé le 2026-12-01 : `quay.io/keycloak/keycloak:26.8.2` existe et démarre.

Voir [[Keycloak]].
