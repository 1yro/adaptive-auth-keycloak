"""Crée dans le realm « adaptive » le flux de connexion adaptatif et le client de laboratoire.

Pourquoi un script et pas le JSON du realm : importer des flux personnalisés oblige à y recopier
tous les flux par défaut de Keycloak. Ici, seuls nos flux sont créés, par l'API d'administration.
Idempotent : si le flux existe déjà, rien n'est modifié.

Structure créée :
  adaptive-browser
  ├─ Cookie                                      (alternative)
  └─ adaptive-forms                              (alternative)
     ├─ Identifiant + mot de passe               requis
     ├─ Adaptatif - évaluation du risque         requis, niveau configurable
     ├─ adaptive-critical                        conditionnel : niveau critical
     │  └─ Refuser l'accès
     ├─ adaptive-mfa                             conditionnel : niveaux moderate, high
     │  ├─ Exiger un second facteur existant
     │  └─ Formulaire OTP
     └─ Adaptatif - cookie d'appareil            requis

Le client public `adaptive-lab` utilise ce flux ; `demo-app` garde le flux standard.

Usage (pile démarrée, bibliothèque standard seulement) : python3 keycloak/provision_flows.py
"""

import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REALM = "adaptive"
LAB_CLIENT = "adaptive-lab"
REDIRECT = "http://localhost:3000/callback"


def load_env():
    values = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        name, separator, value = line.partition("=")
        if separator and not line.lstrip().startswith("#"):
            values[name.strip()] = value
    return values


ENV = load_env()
BASE = f"http://127.0.0.1:{ENV.get('KEYCLOAK_PORT', '8080')}"


def call(token, method, path, body=None, expect=(200, 201, 204)):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Authorization": f"Bearer {token}"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(f"{BASE}/admin/realms/{REALM}{path}", data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=30) as reply:
            raw = reply.read()
            location = reply.headers.get("Location")
    except urllib.error.HTTPError as error:
        raise SystemExit(f"{method} {path} -> {error.code} {error.read().decode()[:300]}") from None
    return (json.loads(raw) if raw else None), location


def get_token():
    body = urllib.parse.urlencode(
        {
            "grant_type": "password",
            "client_id": "admin-cli",
            "username": ENV["KEYCLOAK_ADMIN_USERNAME"],
            "password": ENV["KEYCLOAK_ADMIN_PASSWORD"],
        }
    ).encode()
    with urllib.request.urlopen(f"{BASE}/realms/master/protocol/openid-connect/token", data=body, timeout=30) as reply:
        return json.load(reply)["access_token"]


def main() -> int:
    token = get_token()
    flows, _ = call(token, "GET", "/authentication/flows")
    if any(flow["alias"] == "adaptive-browser" for flow in flows):
        print("Flux adaptive-browser déjà présent : rien à faire.")
        flow_id = next(flow["id"] for flow in flows if flow["alias"] == "adaptive-browser")
    else:
        flow_id = create_flows(token)
        print("Flux adaptive-browser créé.")

    clients, _ = call(token, "GET", f"/clients?clientId={LAB_CLIENT}")
    if clients:
        print(f"Client {LAB_CLIENT} déjà présent.")
    else:
        call(
            token,
            "POST",
            "/clients",
            {
                "clientId": LAB_CLIENT,
                "name": "Client de laboratoire (flux adaptatif)",
                "enabled": True,
                "protocol": "openid-connect",
                "publicClient": True,
                "standardFlowEnabled": True,
                "implicitFlowEnabled": False,
                "directAccessGrantsEnabled": False,
                "redirectUris": [REDIRECT],
                "attributes": {"pkce.code.challenge.method": "S256"},
                "authenticationFlowBindingOverrides": {"browser": flow_id},
            },
        )
        print(f"Client {LAB_CLIENT} créé.")
    return 0


def create_flows(token):
    def add_flow(alias, description):
        call(
            token,
            "POST",
            "/authentication/flows",
            {"alias": alias, "description": description, "providerId": "basic-flow", "topLevel": True, "builtIn": False},
        )

    def add_subflow(parent, alias, description):
        call(
            token,
            "POST",
            f"/authentication/flows/{urllib.parse.quote(parent)}/executions/flow",
            {"alias": alias, "type": "basic-flow", "provider": "registration-page-form", "description": description},
        )

    def add_execution(parent, provider):
        call(token, "POST", f"/authentication/flows/{urllib.parse.quote(parent)}/executions/execution", {"provider": provider})

    add_flow("adaptive-browser", "Connexion adaptative : le niveau de risque décide des contrôles")
    add_execution("adaptive-browser", "auth-cookie")
    add_subflow("adaptive-browser", "adaptive-forms", "Identifiants, évaluation du risque, contrôles")
    add_execution("adaptive-forms", "auth-username-password-form")
    add_execution("adaptive-forms", "adaptive-risk-evaluate")
    add_subflow("adaptive-forms", "adaptive-critical", "Niveau critique : refus")
    add_execution("adaptive-critical", "adaptive-condition-risk-level")
    add_execution("adaptive-critical", "deny-access-authenticator")
    add_subflow("adaptive-forms", "adaptive-mfa", "Niveaux modéré et élevé : second facteur")
    add_execution("adaptive-mfa", "adaptive-condition-risk-level")
    add_execution("adaptive-mfa", "adaptive-require-second-factor")
    add_execution("adaptive-mfa", "auth-otp-form")
    add_execution("adaptive-forms", "adaptive-device-cookie")

    requirements = {
        "auth-cookie": "ALTERNATIVE",
        "adaptive-forms": "ALTERNATIVE",
        "auth-username-password-form": "REQUIRED",
        "adaptive-risk-evaluate": "REQUIRED",
        "adaptive-critical": "CONDITIONAL",
        "deny-access-authenticator": "REQUIRED",
        "adaptive-mfa": "CONDITIONAL",
        "adaptive-require-second-factor": "REQUIRED",
        "auth-otp-form": "REQUIRED",
        "adaptive-device-cookie": "REQUIRED",
    }
    configs = {
        "adaptive-risk-evaluate": ("adaptive-risk-evaluate-config", {"source": "engine", "level": "high"}),
    }
    executions, _ = call(token, "GET", "/authentication/flows/adaptive-browser/executions")
    seen_conditions = 0
    for execution in executions:
        key = execution.get("providerId") or execution["displayName"]
        if execution.get("authenticationFlow"):
            key = execution["displayName"]
        if key == "adaptive-condition-risk-level":
            alias, levels = [("adaptive-condition-critical", "critical"), ("adaptive-condition-moderate-high", "moderate,high")][seen_conditions]
            seen_conditions += 1
            execution["requirement"] = "REQUIRED"
            call(token, "PUT", "/authentication/flows/adaptive-browser/executions", execution)
            call(token, "POST", f"/authentication/executions/{execution['id']}/config", {"alias": alias, "config": {"levels": levels}})
            continue
        execution["requirement"] = requirements[key]
        call(token, "PUT", "/authentication/flows/adaptive-browser/executions", execution)
        if key in configs:
            alias, config = configs[key]
            call(token, "POST", f"/authentication/executions/{execution['id']}/config", {"alias": alias, "config": config})

    flows, _ = call(token, "GET", "/authentication/flows")
    return next(flow["id"] for flow in flows if flow["alias"] == "adaptive-browser")


if __name__ == "__main__":
    sys.exit(main())
