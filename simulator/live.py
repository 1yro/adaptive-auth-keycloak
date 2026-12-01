"""Rejeu du flux adaptatif (C3) par l'API HTTP RÉELLE du moteur et sa base PostgreSQL.

À exécuter DANS le conteneur du moteur (l'API n'est pas publiée sur l'hôte) :

    tar -C <dépôt> -cf - --exclude=__pycache__ --exclude=tests --exclude=out simulator \\
      | docker compose exec -T risk-engine sh -c 'mkdir -p /tmp/sim && tar -xf - -C /tmp/sim'
    docker compose exec -T risk-engine sh -c 'cd /tmp/sim && PYTHONPATH=/app python -m simulator.live EVENTS.jsonl OUT'

Le rejeu utilise la même logique que le rejeu hors ligne (replay.replay_c3) ; seul le service change :
chaque décision et chaque événement passent par HTTP, avec les horodatages simulés. On peut ainsi
vérifier que les décisions du déploiement réel sont celles du rejeu et mesurer le temps de réponse
du moteur avec un historique réaliste. Les comptes du rejeu portent un préfixe unique et sont
supprimés de la base à la fin.
"""

import http.client
import json
import os
import secrets
import sys
import time
from datetime import timezone
from pathlib import Path
from types import SimpleNamespace

from . import replay


class HttpService:
    """Même interface que RiskService, par l'API du moteur."""

    def __init__(self, host="127.0.0.1", port=8000, prefix=""):
        self.connection = http.client.HTTPConnection(host, port, timeout=30)
        self.token = os.environ["RISK_SERVICE_TOKEN"]
        self.prefix = prefix
        self.round_trips_ms, self.server_ms = [], []

    def _post(self, path, body):
        payload = json.dumps(body).encode()
        started = time.perf_counter()
        self.connection.request("POST", path, payload,
                                {"Authorization": "Bearer " + self.token, "Content-Type": "application/json"})
        response = self.connection.getresponse()
        data = response.read()
        elapsed = (time.perf_counter() - started) * 1000
        if response.status not in (200, 202):
            raise RuntimeError(f"{path} : HTTP {response.status} {data[:200]!r}")
        return json.loads(data) if data else None, elapsed

    @staticmethod
    def _body(username, ip, agent, token, when, prefix):
        body = {"username": prefix + username, "ip": ip, "user_agent": agent,
                "timestamp": when.astimezone(timezone.utc).isoformat()}
        if token:
            body["device_token"] = token
        return body

    def evaluate(self, username, ip, agent, token, when):
        reply, elapsed = self._post("/v1/evaluate", self._body(username, ip, agent, token, when, self.prefix))
        self.round_trips_ms.append(elapsed)
        self.server_ms.append(reply["evaluated_in_ms"])
        return SimpleNamespace(
            level=reply["level"], score=reply["score"],
            signals=[SimpleNamespace(id=s["id"], fired=s["fired"]) for s in reply["signals"]])

    def record_success(self, username, ip, agent, token, when):
        self._post("/v1/events", {**self._body(username, ip, agent, token, when, self.prefix), "type": "success"})

    def record_failure(self, username, ip, agent, when):
        self._post("/v1/events", {**self._body(username, ip, agent, None, when, self.prefix), "type": "failure"})


def percentile(values, share):
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(share * len(ordered)))]


def describe(values):
    return {"n": len(values), "median": round(percentile(values, 0.5), 2), "p95": round(percentile(values, 0.95), 2),
            "p99": round(percentile(values, 0.99), 2), "max": round(max(values), 2),
            "mean": round(sum(values) / len(values), 2)}


def erase(usernames, prefix):
    """Supprime de la base tout ce que ce rejeu y a écrit."""
    import psycopg
    from risk_engine.pseudonym import Pseudonymizer

    pseudonyms = Pseudonymizer(os.environ["RISK_PSEUDONYM_KEY"].encode("utf-8"))
    hashes = sorted({pseudonyms.account(prefix + name) for name in usernames})
    with psycopg.connect(os.environ["RISK_DATABASE_URL"]) as connection:
        for table in ("login_events", "devices", "decisions"):
            connection.execute(f"DELETE FROM {table} WHERE account_hash = ANY(%s)", (hashes,))


def main(events_path, out_path):
    events = [json.loads(line) for line in Path(events_path).read_text(encoding="ascii").splitlines() if line.strip()]
    prefix = "live-" + secrets.token_hex(4) + "-"
    service = HttpService(port=int(os.environ.get("RISK_ENGINE_PORT", "8000")), prefix=prefix)
    started = time.time()
    try:
        outcomes = replay.replay_c3(events, service=service)
    finally:
        erase({e["username"] for e in events}, prefix)
    replay.write_outcomes(out_path, outcomes)
    print(json.dumps({
        "events": len(events), "evaluations": len(service.round_trips_ms),
        "duration_s": round(time.time() - started, 1),
        "round_trip_ms": describe(service.round_trips_ms), "server_ms": describe(service.server_ms),
    }))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
