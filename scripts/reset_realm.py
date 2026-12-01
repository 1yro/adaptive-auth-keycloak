"""Supprime le realm « adaptive » pour qu'il soit réimporté depuis keycloak/realm/ au prochain
démarrage de Keycloak. Détruit les comptes et sessions de développement de ce realm (le reste
de la base est intact) ; exige --yes.

Usage : python3 scripts/reset_realm.py --yes && docker compose restart keycloak
        python3 keycloak/provision_flows.py        # recrée ensuite le flux adaptatif
"""

import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REALM = "adaptive"


def main(arguments) -> int:
    if "--yes" not in arguments:
        print("Cette commande supprime le realm de développement « adaptive ». Ajouter --yes pour confirmer.", file=sys.stderr)
        return 2
    env = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        name, separator, value = line.partition("=")
        if separator and not line.lstrip().startswith("#"):
            env[name.strip()] = value
    base = f"http://127.0.0.1:{env.get('KEYCLOAK_PORT', '8080')}"
    body = urllib.parse.urlencode(
        {
            "grant_type": "password",
            "client_id": "admin-cli",
            "username": env["KEYCLOAK_ADMIN_USERNAME"],
            "password": env["KEYCLOAK_ADMIN_PASSWORD"],
        }
    ).encode()
    with urllib.request.urlopen(f"{base}/realms/master/protocol/openid-connect/token", data=body, timeout=30) as reply:
        token = json.load(reply)["access_token"]
    request = urllib.request.Request(f"{base}/admin/realms/{REALM}", method="DELETE", headers={"Authorization": f"Bearer {token}"})
    try:
        urllib.request.urlopen(request, timeout=60).close()
        print(f"Realm {REALM} supprimé.")
    except urllib.error.HTTPError as error:
        if error.code != 404:
            raise
        print(f"Realm {REALM} absent : rien à supprimer.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
