#!/bin/bash
# Exécuté une seule fois, à l'initialisation d'un volume vide : deux bases, deux rôles
# sans privilèges d'administration et sans accès croisé.
# Pas de « set » : sans le bit exécutable, l'image officielle « source » ce fichier.
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres \
  -v kc_password="$KC_DB_PASSWORD" -v risk_password="$RISK_DB_PASSWORD" <<'SQL'
CREATE ROLE keycloak LOGIN PASSWORD :'kc_password';
CREATE DATABASE keycloak OWNER keycloak;
REVOKE CONNECT, TEMPORARY ON DATABASE keycloak FROM PUBLIC;

CREATE ROLE risk LOGIN PASSWORD :'risk_password';
CREATE DATABASE risk OWNER risk;
REVOKE CONNECT, TEMPORARY ON DATABASE risk FROM PUBLIC;
SQL
