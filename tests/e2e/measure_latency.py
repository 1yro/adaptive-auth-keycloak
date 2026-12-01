"""Mesure du temps de connexion de bout en bout (phase 10). Ce n'est pas un test : il écrit des mesures.

Trois parcours, mesurés en alternance pour que la dérive de la machine touche chacun de la même façon :
  standard   flux navigateur de Keycloak, mot de passe seul (client demo-app) ;
  fixe       flux adaptatif, niveau fixé à « faible », sans appel au moteur ;
  moteur     flux adaptatif avec appel réel au moteur, contexte familier (niveau faible).
Chaque mesure va de la demande d'autorisation au code d'autorisation reçu, sans saisie humaine ni
JavaScript. La machine (7,7 Go de mémoire) est modeste : les valeurs valent pour ce poste.

    python3 tests/e2e/measure_latency.py --out simulator/results/phase10/latency-login.json
"""

import argparse
import json
import platform
import secrets
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_adaptive_flow as flows  # noqa: E402
import test_oidc as base  # noqa: E402
import test_risk_integration as integration  # noqa: E402

WARMUP, MEASURED = 10, 100
HOME_IP = "10.10.77.7"


def percentile(values, share):
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(share * len(ordered)))]


def describe(values):
    return {"n": len(values), "median_ms": round(percentile(values, 0.5), 1), "p95_ms": round(percentile(values, 0.95), 1),
            "mean_ms": round(sum(values) / len(values), 1), "min_ms": round(min(values), 1), "max_ms": round(max(values), 1)}


def make_user(password):
    name = "lat-" + secrets.token_hex(5)
    base.admin_call("/users", "POST", body={
        "username": name, "enabled": True, "email": f"{name}@example.test", "emailVerified": True,
        "firstName": "Mesure", "lastName": "Latence",
        "credentials": [{"type": "password", "value": password, "temporary": False}]})
    return name, base.admin_call(f"/users?username={name}&exact=true")[0]["id"]


def seed_history(name, device):
    now = datetime.now(timezone.utc).replace(microsecond=0)
    for days in (4, 3, 2, 1):
        integration.engine("/v1/events", {
            "type": "success", "username": name, "ip": HOME_IP, "user_agent": integration.CHROME,
            "device_token": device, "timestamp": (now - timedelta(days=days)).isoformat()})


def timed_login(client, name, password, headers, device=None):
    flow = base.Flow(headers=headers, client_id=client)
    if device:
        flow.browser.set_cookie("ADAPTIVE_DEVICE", device)
    started = time.perf_counter()
    page = flow.authorize()
    middle = time.perf_counter()
    reply = flow.submit(page, {"username": name, "password": password, "credentialId": ""})
    finished = time.perf_counter()
    if flow.code_from(reply) is None:
        raise RuntimeError(f"connexion refusée ({client}) : la mesure n'a pas de sens")
    return (finished - started) * 1000, (middle - started) * 1000, (finished - middle) * 1000


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    headers = {"X-Forwarded-For": HOME_IP, "User-Agent": integration.CHROME}
    password = secrets.token_urlsafe(24)
    accounts = [make_user(password) for _ in range(3)]
    device = "L" + secrets.token_hex(20)
    seed_history(accounts[2][0], device)
    results = {"standard": [], "fixe": [], "moteur": []}
    try:
        flows.set_level("low")  # source « fixed », niveau faible
        for round_number in range(WARMUP + MEASURED):
            flows.set_source("fixed")
            sample_fixed = timed_login("adaptive-lab", accounts[1][0], password, headers)
            sample_standard = timed_login(base.CLIENT, accounts[0][0], password, headers)
            flows.set_source("engine")
            sample_engine = timed_login("adaptive-lab", accounts[2][0], password, headers, device)
            if round_number >= WARMUP:
                for key, sample in (("standard", sample_standard), ("fixe", sample_fixed), ("moteur", sample_engine)):
                    results[key].append(sample)
    finally:
        flows.set_level("high")
        flows.set_source("engine")
        for _, user_id in accounts:
            base.admin_call(f"/users/{user_id}", "DELETE")

    report = {"date": datetime.now(timezone.utc).isoformat(timespec="seconds"), "python": platform.python_version(),
              "warmup_rounds": WARMUP, "measured_rounds": MEASURED, "unit": "ms"}
    for key, samples in results.items():
        report[key] = {"total": describe([s[0] for s in samples]), "page_de_connexion": describe([s[1] for s in samples]),
                       "validation_du_mot_de_passe": describe([s[2] for s in samples])}
    report["surcout_moteur_vs_fixe_median_ms"] = round(
        report["moteur"]["validation_du_mot_de_passe"]["median_ms"] - report["fixe"]["validation_du_mot_de_passe"]["median_ms"], 1)
    report["surcout_moteur_vs_standard_median_ms"] = round(
        report["moteur"]["total"]["median_ms"] - report["standard"]["total"]["median_ms"], 1)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
