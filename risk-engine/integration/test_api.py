"""Tests de l'API réelle (HTTP + PostgreSQL), exécutés DANS le conteneur du moteur :

    docker compose exec -T risk-engine python -m unittest discover -s integration -t . -v

Chaque exécution utilise des comptes et des adresses uniques : l'historique des exécutions
précédentes n'influence pas les résultats.
"""

import json
import os
import random
import unittest
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone

import psycopg

BASE = os.environ.get("RISK_TEST_BASE", "http://127.0.0.1:8000")
TOKEN = os.environ["RISK_SERVICE_TOKEN"]
DATABASE = os.environ["RISK_DATABASE_URL"]
CHROME = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
FIREFOX = "Mozilla/5.0 (X11; Linux x86_64; rv:121.0) Gecko/20100101 Firefox/121.0"


def call(method, path, body=None, token=TOKEN, raw=None, headers=None):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    request = urllib.request.Request(BASE + path, data=data, method=method)
    request.add_header("Content-Type", "application/json")
    if token is not None:
        request.add_header("Authorization", f"Bearer {token}")
    for name, value in (headers or {}).items():
        request.add_header(name, value)
    try:
        with urllib.request.urlopen(request, timeout=10) as reply:
            return reply.status, json.loads(reply.read() or b"null")
    except urllib.error.HTTPError as error:
        with error:
            text = error.read()
        try:
            return error.code, json.loads(text)
        except ValueError:
            return error.code, text


def unique_ip(prefix):
    return f"{prefix}.{random.randint(1, 120)}"


def iso(moment):
    return moment.isoformat()


class Authentication(unittest.TestCase):
    def test_health_needs_no_token(self):
        self.assertEqual(call("GET", "/health", token=None), (200, {"status": "ok"}))

    def test_protected_routes_refuse_missing_or_wrong_credentials(self):
        for path, method in (("/v1/policy", "GET"), ("/v1/evaluate", "POST"), ("/v1/events", "POST"),
                             ("/v1/devices/revoke", "POST"), ("/v1/maintenance/purge", "POST")):
            for token in (None, "wrong-token", TOKEN[:-1], TOKEN + "x", ""):
                status, _ = call(method, path, {}, token=token)
                self.assertEqual(status, 401, f"{method} {path} avec {token!r}")

    def test_other_authorization_schemes_are_refused(self):
        status, _ = call("GET", "/v1/policy", token=None, headers={"Authorization": f"Basic {TOKEN}"})
        self.assertEqual(status, 401)
        status, _ = call("GET", "/v1/policy", token=None, headers={"Authorization": TOKEN})
        self.assertEqual(status, 401)

    def test_documentation_endpoints_are_not_exposed(self):
        for path in ("/docs", "/redoc", "/openapi.json"):
            self.assertEqual(call("GET", path, token=None)[0], 404, path)

    def test_policy_is_readable_with_the_token(self):
        status, body = call("GET", "/v1/policy")
        self.assertEqual(status, 200)
        self.assertEqual(body["thresholds"], {"moderate": 30, "high": 60, "critical": 85})


class Validation(unittest.TestCase):
    def test_unknown_fields_are_refused(self):
        self.assertEqual(call("POST", "/v1/evaluate", {"username": "u", "admin": True})[0], 422)

    def test_oversized_fields_are_refused(self):
        self.assertEqual(call("POST", "/v1/evaluate", {"username": "x" * 5000})[0], 422)

    def test_oversized_bodies_are_refused_before_parsing(self):
        status, _ = call("POST", "/v1/evaluate", raw=b'{"username": "' + b"x" * 40_000 + b'"}')
        self.assertEqual(status, 413)

    def test_timestamps_must_carry_a_timezone(self):
        self.assertEqual(call("POST", "/v1/evaluate", {"username": "u", "timestamp": "2026-06-01T14:00:00"})[0], 422)

    def test_event_type_is_checked_and_success_needs_an_account(self):
        self.assertEqual(call("POST", "/v1/events", {"type": "bogus"})[0], 422)
        self.assertEqual(call("POST", "/v1/events", {"type": "success"})[0], 422)
        self.assertEqual(call("POST", "/v1/events", {"type": "success", "username": "   "})[0], 422)

    def test_malformed_json_is_refused_cleanly(self):
        status, body = call("POST", "/v1/evaluate", raw=b"{not json")
        self.assertEqual(status, 422)
        self.assertNotIn(b"Traceback", json.dumps(body).encode())

    def test_untrusted_values_are_tolerated_not_fatal(self):
        status, body = call("POST", "/v1/evaluate", {
            "username": uuid.uuid4().hex, "ip": "not-an-ip", "user_agent": "\x00" * 100,
            "device_token": "../../etc/passwd"})
        self.assertEqual(status, 200)
        unavailable = {s["id"] for s in body["signals"] if not s["available"]}
        self.assertTrue({"S2", "S3", "S4", "S7", "S8"} <= unavailable)


class Decisions(unittest.TestCase):
    def setUp(self):
        self.user = "user-" + uuid.uuid4().hex[:12]
        self.paris = unique_ip("192.0.2")
        self.now = datetime.now(timezone.utc).replace(microsecond=0)
        self.device = "D" + uuid.uuid4().hex + "ABCDE"

    def event(self, kind, when, ip=None, agent=CHROME, device=None, user=None):
        body = {"type": kind, "username": user or self.user, "ip": ip or self.paris, "user_agent": agent,
                "timestamp": iso(when)}
        if device:
            body["device_token"] = device
        status, _ = call("POST", "/v1/events", body)
        self.assertEqual(status, 202)

    def evaluate(self, when=None, ip=None, agent=CHROME, device=None, user=None):
        body = {"username": user or self.user, "ip": ip or self.paris, "user_agent": agent,
                "timestamp": iso(when or self.now)}
        if device:
            body["device_token"] = device
        status, reply = call("POST", "/v1/evaluate", body)
        self.assertEqual(status, 200, reply)
        return reply

    def enrol(self):
        for days in (4, 3, 2, 1):
            self.event("success", self.now - timedelta(days=days), device=self.device)

    def fired(self, reply):
        return {s["id"] for s in reply["signals"] if s["fired"]}

    def test_response_is_explainable(self):
        reply = self.evaluate()
        self.assertEqual(set(reply), {"level", "score", "signals", "cold_start", "floor_applied", "policy_version", "evaluated_in_ms"})
        self.assertEqual([s["id"] for s in reply["signals"]], [f"S{i}" for i in range(1, 10)])
        self.assertIsInstance(reply["evaluated_in_ms"], float)

    def test_new_account_gets_a_second_factor(self):
        reply = self.evaluate()
        self.assertEqual((reply["level"], reply["cold_start"]), ("moderate", True))

    def test_habitual_login_is_low_and_a_new_device_is_moderate(self):
        self.enrol()
        habitual = self.evaluate(device=self.device)
        self.assertEqual((habitual["level"], habitual["score"]), ("low", 0))
        other = self.evaluate(device="N" + uuid.uuid4().hex + "ABCDE")
        self.assertEqual((other["level"], self.fired(other)), ("moderate", {"S1"}))

    def test_impossible_travel_is_high_and_never_critical_without_an_attack_signal(self):
        self.enrol()
        last = self.now - timedelta(hours=1)
        self.event("success", last, device=self.device)
        reply = self.evaluate(when=last + timedelta(hours=2), ip=unique_ip("203.0.113"), agent=FIREFOX)
        self.assertEqual(reply["level"], "high")
        self.assertTrue({"S1", "S2", "S3", "S4", "S9"} <= self.fired(reply))

    def test_credential_stuffing_from_a_listed_address_is_critical(self):
        self.enrol()
        listed = "203.0.113." + str(random.randint(129, 250))
        for index in range(5):
            self.event("failure", self.now - timedelta(minutes=2), ip=listed, user=f"victim-{uuid.uuid4().hex[:10]}-{index}")
        reply = self.evaluate(when=self.now, ip=listed)
        self.assertEqual(reply["level"], "critical")
        self.assertTrue({"S7", "S8"} <= self.fired(reply))

    def test_revoked_devices_become_unknown(self):
        self.enrol()
        self.assertEqual(call("POST", "/v1/devices/revoke", {"username": self.user}), (200, {"revoked": 1}))
        self.assertIn("S1", self.fired(self.evaluate(device=self.device)))

    def test_history_survives_a_new_request_context_and_is_pseudonymized(self):
        self.enrol()
        self.event("failure", self.now - timedelta(minutes=1))
        self.evaluate(device=self.device)
        with psycopg.connect(DATABASE) as connection:
            texts = connection.execute(
                "SELECT row_to_json(e)::text FROM login_events e WHERE occurred_at > now() - interval '30 days' "
                "UNION ALL SELECT row_to_json(d)::text FROM devices d "
                "UNION ALL SELECT row_to_json(x)::text FROM decisions x WHERE decided_at > now() - interval '30 days'"
            ).fetchall()
            mine = connection.execute("SELECT count(*) FROM login_events WHERE account_hash IS NOT NULL").fetchone()[0]
        self.assertGreater(mine, 0)
        blob = "\n".join(row[0] for row in texts)
        for secret in (self.user, self.paris, CHROME, self.device):
            self.assertNotIn(secret, blob, "donnée personnelle en clair dans la base")

    def test_purge_removes_data_older_than_the_retention(self):
        old = self.now - timedelta(days=400)
        self.event("success", old, device=self.device)
        status, body = call("POST", "/v1/maintenance/purge")
        self.assertEqual(status, 200)
        self.assertGreaterEqual(body["removed"], 1)
        with psycopg.connect(DATABASE) as connection:
            remaining = connection.execute("SELECT count(*) FROM login_events WHERE occurred_at < now() - interval '200 days'").fetchone()[0]
        self.assertEqual(remaining, 0)


class Database(unittest.TestCase):
    def test_migration_is_recorded_once(self):
        with psycopg.connect(DATABASE) as connection:
            versions = [row[0] for row in connection.execute("SELECT version FROM schema_migrations ORDER BY version")]
        self.assertEqual(versions, ["0001_initial"])

    def test_the_service_role_is_not_privileged(self):
        with psycopg.connect(DATABASE) as connection:
            row = connection.execute("SELECT rolsuper, rolcreaterole, rolcreatedb FROM pg_roles WHERE rolname = current_user").fetchone()
        self.assertEqual(row, (False, False, False))


if __name__ == "__main__":
    unittest.main()
