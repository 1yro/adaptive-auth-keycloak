#!/usr/bin/env bash
# Test de fumée de l'environnement (phase 4). Pile démarrée, sous Linux ou WSL :
#   bash scripts/smoke_test.sh
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1

set -a
# shellcheck disable=SC1091
. ./.env || exit 1
set +a

base="http://127.0.0.1:${KEYCLOAK_PORT:-8080}"
failures=0

report() { # report <code retour> <libellé>
  if [ "$1" -eq 0 ]; then
    echo "OK     $2"
  else
    echo "ECHEC  $2"
    failures=$((failures + 1))
  fi
}

health() { docker inspect -f '{{.State.Health.Status}}' "$(docker compose ps -aq "$1")"; }

# psql depuis le conteneur, via son adresse réseau pour imposer l'authentification par mot de passe.
# Le mot de passe est lu dans l'environnement du conteneur.
sql() { # sql <rôle> <variable du mot de passe> <base> <requête>
  docker compose exec -T postgres bash -c \
    'PGPASSWORD="${!2}" psql -h "$(hostname -i)" -U "$1" -d "$3" -tAc "$4" 2>&1' _ "$@"
}

[ "$(health postgres)" = healthy ]
report $? "PostgreSQL en bonne santé"

[ "$(health keycloak)" = healthy ]
report $? "Keycloak en bonne santé"

[ "$(health risk-engine)" = healthy ]
report $? "Moteur de risque en bonne santé"

docker compose exec -T risk-engine python -c "
import sys, urllib.error, urllib.request
try:
    urllib.request.urlopen('http://127.0.0.1:8000/v1/policy', timeout=3)
except urllib.error.HTTPError as error:
    sys.exit(0 if error.code == 401 else 1)
sys.exit(1)" </dev/null
report $? "Moteur de risque : requête sans jeton refusée (401)"

discovery=$(curl -fsS --max-time 10 "$base/realms/master/.well-known/openid-configuration")
grep -q "\"issuer\":\"$base/realms/master\"" <<<"$discovery"
report $? "Découverte OIDC accessible, émetteur attendu"
grep -q '"S256"' <<<"$discovery"
report $? "PKCE S256 annoncé"

# L'identifiant passe par l'entrée standard pour ne pas apparaître dans la liste des processus.
printf 'grant_type=password&client_id=admin-cli&username=%s&password=%s' \
  "$KEYCLOAK_ADMIN_USERNAME" "$KEYCLOAK_ADMIN_PASSWORD" |
  curl -fsS --max-time 10 --data-binary @- "$base/realms/master/protocol/openid-connect/token" 2>/dev/null |
  grep -q '"access_token"'
report $? "Connexion de l'administrateur généré"

[ "$(sql keycloak KC_DB_PASSWORD keycloak "select count(*) from realm where name = 'master'")" = 1 ]
report $? "Keycloak persiste ses données dans PostgreSQL"

[ "$(sql risk RISK_DB_PASSWORD risk 'select 1')" = 1 ]
report $? "Rôle risk : accès à sa base"

# Réussit si psql échoue avec le message attendu. La sortie est capturée : dans un tube,
# « pipefail » propagerait l'échec voulu de psql.
refused() { # refused <message attendu> <arguments de sql>
  local expected=$1 output
  shift
  output=$(sql "$@") && return 1
  grep -q "$expected" <<<"$output"
}

refused 'permission denied' risk RISK_DB_PASSWORD keycloak 'select 1'
report $? "Rôle risk : base keycloak refusée"

refused 'permission denied' keycloak KC_DB_PASSWORD risk 'select 1'
report $? "Rôle keycloak : base risk refusée"

refused 'password authentication failed' risk KC_DB_PASSWORD risk 'select 1'
report $? "Mot de passe erroné refusé"

[ "$(sql risk RISK_DB_PASSWORD risk "select count(*) from pg_roles where rolname in ('keycloak', 'risk') and (rolsuper or rolcreaterole or rolcreatedb)")" = 0 ]
report $? "Rôles applicatifs sans privilèges d'administration"

published=$(docker inspect -f '{{range $port, $b := .NetworkSettings.Ports}}{{range $b}}{{.HostIp}}>{{$port}} {{end}}{{end}}' \
  "$(docker compose ps -q keycloak)" "$(docker compose ps -q postgres)" "$(docker compose ps -q risk-engine)" | tr -s ' \n' ' ')
[ "${published% }" = "127.0.0.1>8080/tcp" ]
report $? "Seul le port HTTP de Keycloak est publié, sur 127.0.0.1 (ni PostgreSQL, ni le moteur)"

git check-ignore -q .env && ! git ls-files --error-unmatch .env >/dev/null 2>&1
report $? ".env ignoré par Git et non suivi"

echo "$failures échec(s)"
[ "$failures" -eq 0 ]
