"""Géolocalisation, réputation, User-Agent, pseudonymisation."""

import ipaddress
import tempfile
import unittest
from pathlib import Path

from risk_engine import useragent
from risk_engine.geo import GeoInfo, GeoTable, distance_km, parse_ip
from risk_engine.pseudonym import Pseudonymizer
from risk_engine.reputation import ReputationList
from tests.helpers import NEW_YORK, PARIS, ROOT, TOKYO

KEY = b"k" * 32


class Distance(unittest.TestCase):
    def test_known_distances(self):
        self.assertAlmostEqual(distance_km(*PARIS, *NEW_YORK), 5837, delta=40)
        self.assertAlmostEqual(distance_km(*PARIS, *TOKYO), 9710, delta=60)

    def test_zero_and_antipodal(self):
        self.assertEqual(distance_km(10, 20, 10, 20), 0)
        self.assertAlmostEqual(distance_km(0, 0, 0, 180), 20015, delta=5)

    def test_symmetric(self):
        self.assertAlmostEqual(distance_km(*PARIS, *TOKYO), distance_km(*TOKYO, *PARIS))


class ParseIp(unittest.TestCase):
    def test_valid_addresses(self):
        self.assertEqual(parse_ip("192.0.2.1"), ipaddress.ip_address("192.0.2.1"))
        self.assertEqual(parse_ip(" 2001:db8::1 "), ipaddress.ip_address("2001:db8::1"))

    def test_mapped_ipv4_is_normalized(self):
        self.assertEqual(parse_ip("::ffff:192.0.2.1"), ipaddress.ip_address("192.0.2.1"))

    def test_garbage_is_none(self):
        for value in ("999.1.1.1", "", "abc", "1.2.3", None, 42, "192.0.2.1/24", "a" * 500):
            self.assertIsNone(parse_ip(value), repr(value))


class Geo(unittest.TestCase):
    def table(self):
        rows = [
            (ipaddress.ip_network("10.0.0.0/8"), GeoInfo("AA", 1, 1)),
            (ipaddress.ip_network("10.1.0.0/16"), GeoInfo("BB", 2, 2)),
            (ipaddress.ip_network("2001:db8::/32"), GeoInfo("CC", 3, 3)),
        ]
        return GeoTable(rows)

    def test_longest_prefix_wins(self):
        table = self.table()
        self.assertEqual(table.lookup(ipaddress.ip_address("10.1.2.3")).country, "BB")
        self.assertEqual(table.lookup(ipaddress.ip_address("10.2.2.3")).country, "AA")

    def test_ipv6_and_misses(self):
        table = self.table()
        self.assertEqual(table.lookup(ipaddress.ip_address("2001:db8::5")).country, "CC")
        self.assertIsNone(table.lookup(ipaddress.ip_address("8.8.8.8")))
        self.assertIsNone(table.lookup(None))

    def test_laboratory_table(self):
        table = GeoTable.from_csv(ROOT / "data" / "geo-lab.csv")
        self.assertEqual(table.lookup(parse_ip("192.0.2.77")).country, "FR")
        self.assertEqual(table.lookup(parse_ip("198.51.100.5")).country, "US")
        self.assertEqual(table.lookup(parse_ip("203.0.113.9")).country, "JP")
        self.assertEqual(table.lookup(parse_ip("2001:db8::1")).country, "DE")

    def test_private_simulator_ranges_are_located(self):
        table = GeoTable.from_csv(ROOT / "data" / "geo-lab.csv")
        self.assertEqual(table.lookup(parse_ip("10.10.3.4")).country, "FR")
        self.assertEqual(table.lookup(parse_ip("10.20.3.4")).country, "US")
        self.assertEqual(table.lookup(parse_ip("10.30.3.4")).country, "JP")
        self.assertIsNone(table.lookup(parse_ip("10.99.3.4")))

    def test_docker_gateway_is_not_located(self):
        table = GeoTable.from_csv(ROOT / "data" / "geo-lab.csv")
        self.assertIsNone(table.lookup(parse_ip("172.18.0.1")))


class Reputation(unittest.TestCase):
    def test_file_with_comments(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "list.txt"
            path.write_text("# commentaire\n\n198.51.100.0/24  # fin de ligne\n2001:db8::/48\n", encoding="utf-8")
            listed = ReputationList.from_file(path)
        self.assertTrue(listed.contains(parse_ip("198.51.100.200")))
        self.assertTrue(listed.contains(parse_ip("2001:db8::9")))
        self.assertFalse(listed.contains(parse_ip("192.0.2.1")))
        self.assertFalse(listed.contains(None))

    def test_laboratory_list_covers_only_the_upper_half_of_the_japanese_range(self):
        listed = ReputationList.from_file(ROOT / "data" / "reputation-lab.txt")
        self.assertTrue(listed.contains(parse_ip("203.0.113.200")))
        self.assertFalse(listed.contains(parse_ip("203.0.113.20")))
        self.assertTrue(listed.contains(parse_ip("10.30.200.1")))
        self.assertFalse(listed.contains(parse_ip("10.30.20.1")))


class UserAgent(unittest.TestCase):
    CASES = {
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36": ("Chrome", "Windows"),
        "Mozilla/5.0 (X11; Linux x86_64; rv:121.0) Gecko/20100101 Firefox/121.0": ("Firefox", "Linux"),
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15": ("Safari", "macOS"),
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36 Edg/120.0": ("Edge", "Windows"),
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Version/17.0 Mobile/15E148 Safari/604.1": ("Safari", "iOS"),
        "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/120.0 Mobile Safari/537.36": ("Chrome", "Android"),
        "curl/8.5.0": ("Other", "Other"),
        "Python-urllib/3.13": ("Other", "Other"),
    }

    def test_families(self):
        for header, expected in self.CASES.items():
            self.assertEqual(useragent.parse(header), expected, header)

    def test_absent_or_hostile_values_never_raise(self):
        for value in (None, "", 12, b"bytes", "x" * 100_000, "\x00\x01", "Chrome/" * 5000):
            self.assertEqual(len(useragent.parse(value)), 2)


class Pseudonyms(unittest.TestCase):
    def test_deterministic_and_hex(self):
        p = Pseudonymizer(KEY)
        self.assertEqual(p.ip("192.0.2.1"), p.ip("192.0.2.1"))
        self.assertRegex(p.ip("192.0.2.1"), r"^[0-9a-f]{64}$")

    def test_depends_on_the_key(self):
        self.assertNotEqual(Pseudonymizer(KEY).ip("192.0.2.1"), Pseudonymizer(b"z" * 32).ip("192.0.2.1"))

    def test_domains_are_separated(self):
        p = Pseudonymizer(KEY)
        self.assertNotEqual(p.ip("alice"), p.account("alice"))

    def test_account_names_are_normalized(self):
        p = Pseudonymizer(KEY)
        self.assertEqual(p.account("Alice"), p.account("  alice "))

    def test_empty_account_has_no_pseudonym(self):
        p = Pseudonymizer(KEY)
        for value in ("", "   ", None, 5):
            self.assertIsNone(p.account(value))

    def test_long_names_are_truncated_not_rejected(self):
        p = Pseudonymizer(KEY)
        self.assertEqual(p.account("a" * 255), p.account("a" * 5000))

    def test_malformed_device_tokens_are_ignored(self):
        p = Pseudonymizer(KEY)
        for token in (None, "", "short", "has space in the middle 1234", "é" * 20, "a" * 129, 7):
            self.assertIsNone(p.device(token), repr(token))
        self.assertRegex(p.device("A" * 43), r"^[0-9a-f]{64}$")

    def test_short_key_is_refused(self):
        with self.assertRaises(ValueError):
            Pseudonymizer(b"too short")

    def test_digest_never_contains_the_value(self):
        self.assertNotIn("192.0.2.1", Pseudonymizer(KEY).ip("192.0.2.1"))


if __name__ == "__main__":
    unittest.main()
