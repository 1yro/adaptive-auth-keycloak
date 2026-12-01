"""Parité des deux stockages : le même flux d'événements donne les mêmes décisions avec le stockage
en mémoire (utilisé par les simulations) et avec PostgreSQL (utilisé par le service).

    docker compose exec -T risk-engine python -m unittest integration.test_store_parity -v
"""

import os
import secrets
import unittest
from datetime import datetime, timedelta, timezone

import psycopg

from risk_engine.geo import GeoTable
from risk_engine.policy import load_policy
from risk_engine.pseudonym import Pseudonymizer
from risk_engine.reputation import ReputationList
from risk_engine.service import RiskService
from risk_engine.settings import ROOT
from risk_engine.store import MemoryStore
from risk_engine.store_postgres import PostgresStore

DSN = os.environ["RISK_DATABASE_URL"]
AGENTS = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64; rv:121.0) Gecko/20100101 Firefox/121.0",
    "curl/8.5.0",
)
ADDRESSES = ("10.10.1.4", "10.10.9.9", "10.20.3.3", "10.30.5.5", "10.30.200.7", "192.0.2.10", "not-an-ip")


class Parity(unittest.TestCase):
    def setUp(self):
        key = secrets.token_bytes(32)  # clé propre à l'essai : aucune donnée partagée avec d'autres
        self.pseudonyms = Pseudonymizer(key)
        self.policy = load_policy(ROOT / "policy" / "default.json")
        geo = GeoTable.from_csv(ROOT / "data" / "geo-lab.csv")
        reputation = ReputationList.from_file(ROOT / "data" / "reputation-lab.txt")
        self.postgres_store = PostgresStore(DSN, max_size=2)
        self.addCleanup(self.postgres_store.close)
        self.memory = RiskService(MemoryStore(), self.policy, geo, reputation, self.pseudonyms)
        self.postgres = RiskService(self.postgres_store, self.policy, geo, reputation, self.pseudonyms)
        self.accounts = [f"parity-{secrets.token_hex(4)}-{n}" for n in range(6)]
        self.addCleanup(self.erase)

    def erase(self):
        account_hashes = [self.pseudonyms.account(name) for name in self.accounts]
        ip_hashes = [self.pseudonyms.ip(ip) for ip in ADDRESSES[:-1]]
        with psycopg.connect(DSN) as connection:
            connection.execute("DELETE FROM login_events WHERE account_hash = ANY(%s) OR ip_hash = ANY(%s)", (account_hashes, ip_hashes))
            connection.execute("DELETE FROM devices WHERE account_hash = ANY(%s)", (account_hashes,))
            connection.execute("DELETE FROM decisions WHERE account_hash = ANY(%s)", (account_hashes,))

    def script(self, count=400):
        """Suite déterministe (congruence linéaire) : horodatages tous distincts, mélange de succès,
        d'échecs, d'appareils, de pays, d'agents et d'adresses illisibles."""
        state, moment = 12345, datetime(2026, 5, 1, 8, 0, tzinfo=timezone.utc)
        for _ in range(count):
            state = (state * 1103515245 + 12345) % 2**31
            moment += timedelta(seconds=7 + state % 20000)
            yield {
                "when": moment,
                "kind": ("failure", "success", "success", "evaluate")[state % 4],
                "username": self.accounts[(state >> 3) % len(self.accounts)],
                "ip": ADDRESSES[(state >> 7) % len(ADDRESSES)],
                "agent": AGENTS[(state >> 11) % len(AGENTS)],
                "device": None if (state >> 13) % 3 == 0 else "D" + str((state >> 15) % 5) * 20,
            }

    def test_same_events_give_the_same_decisions(self):
        compared = 0
        for step in self.script():
            for service in (self.memory, self.postgres):
                if step["kind"] == "failure":
                    service.record_failure(step["username"], step["ip"], step["agent"], step["when"])
                elif step["kind"] == "success":
                    service.record_success(step["username"], step["ip"], step["agent"], step["device"], step["when"])
            if step["kind"] == "evaluate":
                a = self.memory.evaluate(step["username"], step["ip"], step["agent"], step["device"], step["when"])
                b = self.postgres.evaluate(step["username"], step["ip"], step["agent"], step["device"], step["when"])
                self.assertEqual(a.as_dict(), b.as_dict(), step)
                compared += 1
        self.assertGreater(compared, 60, "trop peu de décisions comparées")

    def test_the_script_exercises_several_levels(self):
        levels = set()
        for step in self.script():
            if step["kind"] == "evaluate":
                levels.add(self.memory.evaluate(step["username"], step["ip"], step["agent"], step["device"], step["when"]).level)
            elif step["kind"] == "success":
                self.memory.record_success(step["username"], step["ip"], step["agent"], step["device"], step["when"])
            else:
                self.memory.record_failure(step["username"], step["ip"], step["agent"], step["when"])
        self.assertGreaterEqual(len(levels), 3, levels)

    def test_device_revocation_agrees(self):
        name, token = self.accounts[0], "D" + "0" * 20
        account, device = self.pseudonyms.account(name), self.pseudonyms.device(token)
        moment = datetime(2026, 5, 1, 8, 0, tzinfo=timezone.utc)
        for service in (self.memory, self.postgres):
            service.record_success(name, "10.10.1.4", AGENTS[0], token, moment)
        self.assertEqual([s.store.device_known(account, device) for s in (self.memory, self.postgres)], [True, True])
        revoked = [service.revoke_devices(name) for service in (self.memory, self.postgres)]
        self.assertEqual(revoked, [1, 1])
        self.assertEqual([s.store.device_known(account, device) for s in (self.memory, self.postgres)], [False, False])
        for service in (self.memory, self.postgres):  # un nouveau succès ne ressuscite pas un appareil révoqué
            service.record_success(name, "10.10.1.4", AGENTS[0], token, moment + timedelta(days=1))
        self.assertEqual([s.store.device_known(account, device) for s in (self.memory, self.postgres)], [False, False])

if __name__ == "__main__":
    unittest.main()
