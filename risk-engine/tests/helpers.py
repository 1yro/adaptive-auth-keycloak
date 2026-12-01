"""Fabriques de contexte et d'historique pour les tests des signaux."""

from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

from risk_engine.model import Context, History, SuccessRecord
from risk_engine.policy import load_policy

ROOT = Path(__file__).resolve().parents[1]
POLICY = load_policy(ROOT / "policy" / "default.json")
NOW = datetime(2026, 6, 15, 14, 0, tzinfo=timezone.utc)

PARIS = (48.85, 2.35)
NEW_YORK = (40.71, -74.01)
TOKYO = (35.68, 139.69)


def policy(**changes):
    return replace(POLICY, **changes)


def weights(**changes):
    return replace(POLICY, weights={**POLICY.weights, **changes})


def ctx(**overrides):
    values = dict(
        at=NOW, account_hash="account", ip_hash="ip-new", country="FR", lat=PARIS[0], lon=PARIS[1],
        browser="Chrome", os="Windows", device_hash=None, reputation_listed=False,
    )
    values.update(overrides)
    return Context(**values)


def success(**overrides):
    values = dict(
        at=NOW - timedelta(days=1), ip_hash="ip-old", country="FR", lat=PARIS[0], lon=PARIS[1],
        browser="Chrome", os="Windows",
    )
    values.update(overrides)
    return SuccessRecord(**values)


def history(successes=(), account_failures=0, failed_accounts_for_ip=0, device_known=False):
    return History(tuple(successes), account_failures, failed_accounts_for_ip, device_known)


def usual(count=5, **overrides):
    """`count` connexions habituelles, une par jour, à la même heure que NOW."""
    return [success(at=NOW - timedelta(days=day + 1), **overrides) for day in range(count)]
