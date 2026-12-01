"""Scénarios de bout en bout du cœur (service + stockage en mémoire), horloge simulée."""

import unittest
from datetime import datetime, timedelta, timezone

from risk_engine.geo import GeoTable
from risk_engine.pseudonym import Pseudonymizer
from risk_engine.reputation import ReputationList
from risk_engine.service import RiskService
from risk_engine.store import MemoryStore
from tests.helpers import POLICY, ROOT

DAY0 = datetime(2026, 6, 1, 14, 0, tzinfo=timezone.utc)
CHROME = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
FIREFOX = "Mozilla/5.0 (X11; Linux x86_64; rv:121.0) Gecko/20100101 Firefox/121.0"
TOKEN = "T" * 43
OTHER_TOKEN = "O" * 43
PARIS_IP, TOKYO_IP, TOKYO_LISTED = "192.0.2.10", "203.0.113.10", "203.0.113.200"


def make_service():
    store = MemoryStore()
    return RiskService(
        store, POLICY,
        GeoTable.from_csv(ROOT / "data" / "geo-lab.csv"),
        ReputationList.from_file(ROOT / "data" / "reputation-lab.txt"),
        Pseudonymizer(b"s" * 32),
    ), store


def enrol(service, days=4, user="alice"):
    """Quatre connexions complètes sur quatre jours, même IP, même navigateur, même appareil."""
    for day in range(days):
        service.record_success(user, PARIS_IP, CHROME, TOKEN, DAY0 + timedelta(days=day))
    return DAY0 + timedelta(days=days)


class Scenarios(unittest.TestCase):
    def setUp(self):
        self.service, self.store = make_service()

    def fired(self, decision):
        return {s.id for s in decision.signals if s.fired}

    def test_brand_new_account_is_asked_for_a_second_factor(self):
        decision = self.service.evaluate("alice", PARIS_IP, CHROME, None, DAY0)
        self.assertEqual(decision.level, "moderate")
        self.assertTrue(decision.cold_start)

    def test_habitual_login_is_low(self):
        now = enrol(self.service)
        decision = self.service.evaluate("alice", PARIS_IP, CHROME, TOKEN, now)
        self.assertEqual((decision.level, decision.score), ("low", 0))
        self.assertFalse(decision.cold_start)

    def test_new_device_alone_is_moderate(self):
        now = enrol(self.service)
        decision = self.service.evaluate("alice", PARIS_IP, CHROME, OTHER_TOKEN, now)
        self.assertEqual((decision.level, self.fired(decision)), ("moderate", {"S1"}))

    def test_stolen_password_from_another_continent_is_high_not_critical(self):
        last_login = enrol(self.service) - timedelta(days=1)
        decision = self.service.evaluate("alice", TOKYO_IP, FIREFOX, None, last_login + timedelta(hours=2))
        self.assertEqual(decision.level, "high")
        self.assertTrue({"S1", "S2", "S3", "S4", "S9"} <= self.fired(decision))

    def test_credential_stuffing_from_a_listed_address_is_critical(self):
        now = enrol(self.service)
        for victim in ("u1", "u2", "u3", "u4", "u5"):
            self.service.record_failure(victim, TOKYO_LISTED, FIREFOX, now)
        decision = self.service.evaluate("alice", TOKYO_LISTED, FIREFOX, None, now + timedelta(minutes=1))
        self.assertEqual(decision.level, "critical")
        self.assertTrue({"S7", "S8"} <= self.fired(decision))

    def test_stuffing_from_a_clean_address_is_still_challenged(self):
        now = enrol(self.service)
        for victim in ("u1", "u2", "u3", "u4", "u5"):
            self.service.record_failure(victim, PARIS_IP, CHROME, now)
        decision = self.service.evaluate("alice", PARIS_IP, CHROME, TOKEN, now + timedelta(minutes=1))
        self.assertIn("S7", self.fired(decision))
        self.assertEqual(decision.level, "moderate")

    def test_velocity_window_expires(self):
        now = enrol(self.service)
        for victim in ("u1", "u2", "u3", "u4", "u5"):
            self.service.record_failure(victim, PARIS_IP, CHROME, now)
        later = self.service.evaluate("alice", PARIS_IP, CHROME, TOKEN, now + timedelta(minutes=11))
        self.assertNotIn("S7", self.fired(later))

    def test_repeated_failures_of_one_account_do_not_look_like_stuffing(self):
        now = enrol(self.service)
        for _ in range(8):
            self.service.record_failure("alice", PARIS_IP, CHROME, now)
        decision = self.service.evaluate("alice", PARIS_IP, CHROME, TOKEN, now + timedelta(minutes=1))
        self.assertNotIn("S7", self.fired(decision))
        self.assertIn("S6", self.fired(decision))

    def test_failures_before_the_last_success_are_settled(self):
        now = enrol(self.service)
        self.service.record_failure("alice", PARIS_IP, CHROME, now)
        self.service.record_failure("alice", PARIS_IP, CHROME, now + timedelta(seconds=5))
        self.assertIn("S6", self.fired(self.service.evaluate("alice", PARIS_IP, CHROME, TOKEN, now + timedelta(minutes=1))))
        self.service.record_success("alice", PARIS_IP, CHROME, TOKEN, now + timedelta(minutes=2))
        self.assertNotIn("S6", self.fired(self.service.evaluate("alice", PARIS_IP, CHROME, TOKEN, now + timedelta(minutes=3))))

    def test_account_failure_window_expires(self):
        now = enrol(self.service)
        self.service.record_failure("alice", PARIS_IP, CHROME, now)
        self.assertNotIn("S6", self.fired(self.service.evaluate("alice", PARIS_IP, CHROME, TOKEN, now + timedelta(minutes=16))))

    def test_revoking_devices_makes_them_unknown_again(self):
        now = enrol(self.service)
        self.assertEqual(self.service.revoke_devices("alice"), 1)
        self.assertIn("S1", self.fired(self.service.evaluate("alice", PARIS_IP, CHROME, TOKEN, now)))

    def test_accounts_are_isolated(self):
        now = enrol(self.service, user="alice")
        decision = self.service.evaluate("bob", PARIS_IP, CHROME, TOKEN, now)
        self.assertTrue(decision.cold_start)

    def test_account_names_are_case_insensitive(self):
        now = enrol(self.service)
        self.assertEqual(self.service.evaluate("ALICE ", PARIS_IP, CHROME, TOKEN, now).level, "low")


class Robustness(unittest.TestCase):
    def setUp(self):
        self.service, self.store = make_service()

    def test_unreadable_address_makes_ip_signals_unavailable(self):
        now = enrol(self.service)
        decision = self.service.evaluate("alice", "not-an-ip", CHROME, TOKEN, now)
        unavailable = {s.id for s in decision.signals if not s.available}
        self.assertEqual(unavailable, {"S2", "S3", "S4", "S7", "S8"})

    def test_unlocated_private_address_keeps_ip_novelty_but_not_geography(self):
        now = enrol(self.service)
        decision = self.service.evaluate("alice", "172.18.0.1", CHROME, TOKEN, now)
        status = {s.id: s for s in decision.signals}
        self.assertTrue(status["S2"].fired)
        self.assertFalse(status["S3"].available)
        self.assertFalse(status["S4"].available)

    def test_missing_username_keeps_working(self):
        decision = self.service.evaluate(None, PARIS_IP, CHROME, None, DAY0)
        self.assertFalse(next(s for s in decision.signals if s.id == "S6").available)

    def test_hostile_values_do_not_raise(self):
        for username in ("", "x" * 10_000, "\x00", "'; DROP TABLE users;--"):
            for agent in (None, "", "A" * 100_000):
                self.service.evaluate(username, "::ffff:1.2.3.4", agent, "../../etc/passwd", DAY0)

    def test_naive_timestamps_are_read_as_utc(self):
        enrol(self.service)
        naive = datetime(2026, 6, 5, 14, 0)
        self.assertEqual(self.service.evaluate("alice", PARIS_IP, CHROME, TOKEN, naive).level, "low")

    def test_success_requires_an_account(self):
        with self.assertRaises(ValueError):
            self.service.record_success(None, PARIS_IP, CHROME, TOKEN, DAY0)
        with self.assertRaises(ValueError):
            self.service.record_success("  ", PARIS_IP, CHROME, TOKEN, DAY0)

    def test_every_decision_is_journaled(self):
        self.service.evaluate("alice", PARIS_IP, CHROME, None, DAY0)
        self.assertEqual(len(self.store.decisions), 1)


class Privacy(unittest.TestCase):
    def test_nothing_personal_is_stored_in_clear(self):
        service, store = make_service()
        secrets = ["alice-secret-name", "192.0.2.10", "203.0.113.200", CHROME, TOKEN]
        service.record_success(secrets[0], secrets[1], secrets[3], secrets[4], DAY0)
        service.record_failure(secrets[0], secrets[2], secrets[3], DAY0)
        service.evaluate(secrets[0], secrets[1], secrets[3], secrets[4], DAY0 + timedelta(minutes=5))
        stored = repr((store.events, store.devices, store.decisions))
        for secret in secrets:
            self.assertNotIn(secret, stored, "donnée personnelle stockée en clair")


class Retention(unittest.TestCase):
    def test_purge_removes_only_what_is_older_than_the_retention(self):
        now = datetime(2026, 9, 1, tzinfo=timezone.utc)
        service, store = RiskService, None
        service, store = make_service()
        service._clock = lambda: now
        service.record_success("alice", PARIS_IP, CHROME, TOKEN, now - timedelta(days=100))
        service.record_success("alice", PARIS_IP, CHROME, "N" * 43, now - timedelta(days=5))
        removed = service.purge()
        self.assertGreaterEqual(removed, 1)
        self.assertEqual(len(store.events), 1)
        self.assertEqual(store.events[0]["at"], now - timedelta(days=5))
        self.assertEqual(len(store.devices), 1)


if __name__ == "__main__":
    unittest.main()
