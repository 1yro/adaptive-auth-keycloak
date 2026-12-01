"""Politique : poids, seuils et paramètres, chargés et validés depuis un fichier JSON versionné."""

import json
from dataclasses import dataclass
from pathlib import Path

SIGNAL_IDS = ("S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8", "S9")
LEVELS = ("low", "moderate", "high", "critical")


class PolicyError(ValueError):
    pass


@dataclass(frozen=True)
class Policy:
    version: str
    weights: dict
    moderate: int
    high: int
    critical: int
    history_days: int
    failures_account_minutes: int
    failures_ip_minutes: int
    retention_days: int
    cold_start_successes: int
    hour_min_successes: int
    hour_tolerance: int
    travel_max_kmh: float
    travel_min_km: float
    s6_cap: int
    velocity_min_accounts: int

    def as_dict(self):
        return {
            "version": self.version,
            "weights": dict(self.weights),
            "thresholds": {"moderate": self.moderate, "high": self.high, "critical": self.critical},
            "windows": {
                "history_days": self.history_days,
                "failures_account_minutes": self.failures_account_minutes,
                "failures_ip_minutes": self.failures_ip_minutes,
                "retention_days": self.retention_days,
            },
            "parameters": {
                "cold_start_successes": self.cold_start_successes,
                "hour_min_successes": self.hour_min_successes,
                "hour_tolerance": self.hour_tolerance,
                "travel_max_kmh": self.travel_max_kmh,
                "travel_min_km": self.travel_min_km,
                "s6_cap": self.s6_cap,
                "velocity_min_accounts": self.velocity_min_accounts,
            },
        }


def _number(section, key, low, high, kind=int):
    if not isinstance(section, dict) or key not in section:
        raise PolicyError(f"clé manquante : {key}")
    value = section[key]
    if isinstance(value, bool) or not isinstance(value, (int, float)) or (kind is int and not isinstance(value, int)):
        raise PolicyError(f"{key} : nombre {'entier ' if kind is int else ''}attendu")
    if not low <= value <= high:
        raise PolicyError(f"{key} : valeur hors de [{low}, {high}]")
    return kind(value)


def parse_policy(data) -> Policy:
    if not isinstance(data, dict):
        raise PolicyError("la politique doit être un objet JSON")
    version = data.get("version")
    if not isinstance(version, str) or not version.strip():
        raise PolicyError("version manquante")

    weights = data.get("weights")
    if not isinstance(weights, dict) or set(weights) != set(SIGNAL_IDS):
        raise PolicyError(f"weights doit définir exactement {', '.join(SIGNAL_IDS)}")
    parsed_weights = {name: _number(weights, name, 0, 100) for name in SIGNAL_IDS}

    thresholds = data.get("thresholds")
    moderate = _number(thresholds, "moderate", 1, 100)
    high = _number(thresholds, "high", 1, 100)
    critical = _number(thresholds, "critical", 1, 100)
    if not moderate < high < critical:
        raise PolicyError("seuils : moderate < high < critical exigé")

    windows, params = data.get("windows"), data.get("parameters")
    return Policy(
        version=version,
        weights=parsed_weights,
        moderate=moderate,
        high=high,
        critical=critical,
        history_days=_number(windows, "history_days", 1, 3650),
        failures_account_minutes=_number(windows, "failures_account_minutes", 1, 1440),
        failures_ip_minutes=_number(windows, "failures_ip_minutes", 1, 1440),
        retention_days=_number(windows, "retention_days", 1, 3650),
        cold_start_successes=_number(params, "cold_start_successes", 0, 1000),
        hour_min_successes=_number(params, "hour_min_successes", 1, 1000),
        hour_tolerance=_number(params, "hour_tolerance", 0, 12),
        travel_max_kmh=_number(params, "travel_max_kmh", 1, 5000, float),
        travel_min_km=_number(params, "travel_min_km", 0, 20000, float),
        s6_cap=_number(params, "s6_cap", 0, 100),
        velocity_min_accounts=_number(params, "velocity_min_accounts", 1, 10000),
    )


def load_policy(path) -> Policy:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise PolicyError(f"politique illisible : {error}") from None
    return parse_policy(data)
