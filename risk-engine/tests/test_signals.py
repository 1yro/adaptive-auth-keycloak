"""Un groupe de tests par signal : déclenchement, non-déclenchement, données manquantes, limites."""

import unittest
from datetime import timedelta, timezone, datetime

from risk_engine import signals as s
from tests.helpers import NEW_YORK, NOW, PARIS, TOKYO, ctx, history, policy, success, usual, weights, POLICY


class S1UnknownDevice(unittest.TestCase):
    def test_known_device_is_quiet(self):
        result = s.s1_unknown_device(ctx(device_hash="d"), history(device_known=True), POLICY, False)
        self.assertFalse(result.fired)
        self.assertEqual(result.points, 0)

    def test_unknown_device_fires_with_its_weight(self):
        result = s.s1_unknown_device(ctx(device_hash="d"), history(), POLICY, False)
        self.assertTrue(result.fired)
        self.assertEqual(result.points, 30)
        self.assertIn("inconnu", result.reason)

    def test_missing_cookie_fires(self):
        result = s.s1_unknown_device(ctx(device_hash=None), history(), POLICY, False)
        self.assertTrue(result.fired)
        self.assertIn("aucun cookie", result.reason)

    def test_not_neutralized_by_cold_start(self):
        self.assertTrue(s.s1_unknown_device(ctx(), history(), POLICY, True).fired)


class S2NewIp(unittest.TestCase):
    def test_missing_ip_is_unavailable_not_safe(self):
        result = s.s2_new_ip(ctx(ip_hash=None), history(usual()), POLICY, False)
        self.assertFalse(result.available)
        self.assertFalse(result.fired)

    def test_cold_start_is_neutral(self):
        result = s.s2_new_ip(ctx(), history(), POLICY, True)
        self.assertFalse(result.fired)
        self.assertTrue(result.available)
        self.assertIn("insuffisant", result.reason)

    def test_seen_ip_is_quiet(self):
        self.assertFalse(s.s2_new_ip(ctx(ip_hash="ip-old"), history(usual()), POLICY, False).fired)

    def test_new_ip_fires(self):
        result = s.s2_new_ip(ctx(ip_hash="ip-new"), history(usual()), POLICY, False)
        self.assertTrue(result.fired)
        self.assertEqual(result.points, 10)

    def test_a_seen_ip_among_several_counts(self):
        records = [success(ip_hash="a"), success(ip_hash="b"), success(ip_hash="ip-new")]
        self.assertFalse(s.s2_new_ip(ctx(ip_hash="ip-new"), history(records), POLICY, False).fired)


class S3UnusualCountry(unittest.TestCase):
    def test_unknown_country_is_unavailable(self):
        result = s.s3_unusual_country(ctx(country=None), history(usual()), POLICY, False)
        self.assertFalse(result.available)

    def test_cold_start_is_neutral(self):
        self.assertFalse(s.s3_unusual_country(ctx(country="JP"), history(), POLICY, True).fired)

    def test_history_without_any_country_is_neutral(self):
        records = [success(country=None), success(country=None)]
        self.assertFalse(s.s3_unusual_country(ctx(country="JP"), history(records), POLICY, False).fired)

    def test_known_country_is_quiet(self):
        self.assertFalse(s.s3_unusual_country(ctx(country="FR"), history(usual()), POLICY, False).fired)

    def test_new_country_fires(self):
        result = s.s3_unusual_country(ctx(country="JP"), history(usual()), POLICY, False)
        self.assertTrue(result.fired)
        self.assertEqual(result.points, 25)

    def test_country_seen_once_among_many_is_known(self):
        records = usual(4) + [success(country="JP")]
        self.assertFalse(s.s3_unusual_country(ctx(country="JP"), history(records), POLICY, False).fired)


class S4ImpossibleTravel(unittest.TestCase):
    def last(self, place, hours_ago):
        return success(at=NOW - timedelta(hours=hours_ago), lat=place[0], lon=place[1])

    def test_unknown_position_is_unavailable(self):
        result = s.s4_impossible_travel(ctx(lat=None, lon=None), history([self.last(PARIS, 5)]), POLICY, False)
        self.assertFalse(result.available)

    def test_no_previous_located_login_is_neutral(self):
        result = s.s4_impossible_travel(ctx(), history([success(lat=None, lon=None)]), POLICY, False)
        self.assertFalse(result.fired)
        self.assertTrue(result.available)

    def test_plausible_long_haul_flight_is_quiet(self):
        # Paris -> New York en 10 h : environ 580 km/h.
        ny = ctx(lat=NEW_YORK[0], lon=NEW_YORK[1], country="US")
        self.assertFalse(s.s4_impossible_travel(ny, history([self.last(PARIS, 10)]), POLICY, False).fired)

    def test_paris_to_tokyo_in_two_hours_fires(self):
        tokyo = ctx(lat=TOKYO[0], lon=TOKYO[1], country="JP")
        result = s.s4_impossible_travel(tokyo, history([self.last(PARIS, 2)]), POLICY, False)
        self.assertTrue(result.fired)
        self.assertEqual(result.points, 40)

    def test_short_distance_never_fires_however_fast(self):
        near = ctx(lat=PARIS[0] + 0.5, lon=PARIS[1])  # environ 55 km
        self.assertFalse(s.s4_impossible_travel(near, history([self.last(PARIS, 0.01)]), POLICY, False).fired)

    def test_speed_exactly_at_the_limit_does_not_fire(self):
        # Paris -> Tokyo : distance D ; durée choisie pour que la vitesse égale la limite.
        from risk_engine.geo import distance_km

        kilometers = distance_km(*PARIS, *TOKYO)
        limit = policy(travel_max_kmh=kilometers / 10.0)  # 10 h exactement
        tokyo = ctx(lat=TOKYO[0], lon=TOKYO[1])
        self.assertFalse(s.s4_impossible_travel(tokyo, history([self.last(PARIS, 10)]), limit, False).fired)
        self.assertTrue(s.s4_impossible_travel(tokyo, history([self.last(PARIS, 9.9)]), limit, False).fired)

    def test_same_instant_does_not_divide_by_zero(self):
        tokyo = ctx(lat=TOKYO[0], lon=TOKYO[1])
        result = s.s4_impossible_travel(tokyo, history([self.last(PARIS, 0)]), POLICY, False)
        self.assertTrue(result.fired)

    def test_clock_going_backwards_is_handled(self):
        tokyo = ctx(lat=TOKYO[0], lon=TOKYO[1])
        future = success(at=NOW + timedelta(hours=1), lat=PARIS[0], lon=PARIS[1])
        self.assertTrue(s.s4_impossible_travel(tokyo, history([future]), POLICY, False).fired)

    def test_compares_with_the_most_recent_located_login(self):
        records = [success(at=NOW - timedelta(hours=1), lat=None, lon=None), self.last(PARIS, 20)]
        tokyo = ctx(lat=TOKYO[0], lon=TOKYO[1])
        self.assertFalse(s.s4_impossible_travel(tokyo, history(records), POLICY, False).fired)


class S5UnusualHour(unittest.TestCase):
    def at_hour(self, hour, minute=0):
        return ctx(at=NOW.replace(hour=hour, minute=minute))

    def test_not_enough_history_is_neutral(self):
        result = s.s5_unusual_hour(self.at_hour(3), history(usual(4)), POLICY, False)
        self.assertFalse(result.fired)
        self.assertIn("insuffisant", result.reason)

    def test_usual_hour_is_quiet(self):
        self.assertFalse(s.s5_unusual_hour(self.at_hour(14), history(usual(5)), POLICY, False).fired)

    def test_one_hour_away_is_within_tolerance(self):
        self.assertFalse(s.s5_unusual_hour(self.at_hour(15, 59), history(usual(5)), POLICY, False).fired)

    def test_two_hours_away_fires(self):
        result = s.s5_unusual_hour(self.at_hour(16), history(usual(5)), POLICY, False)
        self.assertTrue(result.fired)
        self.assertEqual(result.points, 10)

    def test_night_login_for_a_daytime_user_fires(self):
        self.assertTrue(s.s5_unusual_hour(self.at_hour(3), history(usual(5)), POLICY, False).fired)

    def test_distance_wraps_around_midnight(self):
        night = [success(at=NOW.replace(hour=23) - timedelta(days=d + 1)) for d in range(5)]
        self.assertFalse(s.s5_unusual_hour(self.at_hour(0), history(night), POLICY, False).fired)
        self.assertTrue(s.s5_unusual_hour(self.at_hour(2), history(night), POLICY, False).fired)

    def test_hours_are_compared_in_utc_whatever_the_offset(self):
        tokyo_time = datetime(2026, 6, 15, 23, 0, tzinfo=timezone(timedelta(hours=9)))  # 14 h UTC
        self.assertFalse(s.s5_unusual_hour(ctx(at=tokyo_time), history(usual(5)), POLICY, False).fired)

    def test_any_observed_hour_counts(self):
        records = usual(4) + [success(at=NOW.replace(hour=3) - timedelta(days=9))]
        self.assertFalse(s.s5_unusual_hour(self.at_hour(3), history(records), POLICY, False).fired)


class S6RecentFailures(unittest.TestCase):
    def run_with(self, count, **changes):
        return s.s6_recent_failures(ctx(), history(account_failures=count), policy(**changes), False)

    def test_unknown_account_is_unavailable(self):
        result = s.s6_recent_failures(ctx(), history(account_failures=None), POLICY, False)
        self.assertFalse(result.available)

    def test_no_failure_is_quiet(self):
        self.assertFalse(self.run_with(0).fired)

    def test_points_grow_with_failures(self):
        self.assertEqual(self.run_with(1).points, 5)
        self.assertEqual(self.run_with(3).points, 15)

    def test_points_are_capped(self):
        self.assertEqual(self.run_with(5).points, 25)
        self.assertEqual(self.run_with(500).points, 25)

    def test_cap_is_configurable(self):
        self.assertEqual(self.run_with(5, s6_cap=12).points, 12)

    def test_weight_is_the_per_failure_value(self):
        custom = weights(S6=2)
        self.assertEqual(s.s6_recent_failures(ctx(), history(account_failures=4), custom, False).points, 8)


class S7IpVelocity(unittest.TestCase):
    def test_missing_ip_is_unavailable(self):
        self.assertFalse(s.s7_ip_velocity(ctx(ip_hash=None), history(failed_accounts_for_ip=None), POLICY, False).available)

    def test_below_threshold_is_quiet(self):
        self.assertFalse(s.s7_ip_velocity(ctx(), history(failed_accounts_for_ip=4), POLICY, False).fired)

    def test_threshold_fires(self):
        result = s.s7_ip_velocity(ctx(), history(failed_accounts_for_ip=5), POLICY, False)
        self.assertTrue(result.fired)
        self.assertEqual(result.points, 40)

    def test_threshold_is_configurable(self):
        self.assertTrue(s.s7_ip_velocity(ctx(), history(failed_accounts_for_ip=2), policy(velocity_min_accounts=2), False).fired)


class S8IpReputation(unittest.TestCase):
    def test_missing_ip_is_unavailable(self):
        self.assertFalse(s.s8_ip_reputation(ctx(reputation_listed=None), history(), POLICY, False).available)

    def test_listed_ip_fires(self):
        result = s.s8_ip_reputation(ctx(reputation_listed=True), history(), POLICY, False)
        self.assertTrue(result.fired)
        self.assertEqual(result.points, 35)

    def test_unlisted_ip_is_quiet(self):
        self.assertFalse(s.s8_ip_reputation(ctx(reputation_listed=False), history(), POLICY, False).fired)


class S9NewClient(unittest.TestCase):
    def test_cold_start_is_neutral(self):
        self.assertFalse(s.s9_new_client(ctx(browser="Firefox"), history(), POLICY, True).fired)

    def test_same_browser_and_system_is_quiet(self):
        self.assertFalse(s.s9_new_client(ctx(), history(usual(3)), POLICY, False).fired)

    def test_new_browser_fires(self):
        result = s.s9_new_client(ctx(browser="Firefox"), history(usual(3)), POLICY, False)
        self.assertTrue(result.fired)
        self.assertEqual(result.points, 10)
        self.assertIn("navigateur", result.reason)

    def test_new_system_fires(self):
        result = s.s9_new_client(ctx(os="Linux"), history(usual(3)), POLICY, False)
        self.assertTrue(result.fired)
        self.assertIn("système", result.reason)

    def test_both_new_are_reported_once(self):
        result = s.s9_new_client(ctx(browser="Firefox", os="Linux"), history(usual(3)), POLICY, False)
        self.assertEqual(result.points, 10)
        self.assertIn("navigateur et système", result.reason)

    def test_other_family_compares_like_any_value(self):
        self.assertFalse(s.s9_new_client(ctx(browser="Other", os="Other"), history(usual(3, browser="Other", os="Other")), POLICY, False).fired)
        self.assertTrue(s.s9_new_client(ctx(browser="Other"), history(usual(3)), POLICY, False).fired)


if __name__ == "__main__":
    unittest.main()
