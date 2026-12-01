"""Objets échangés entre le service, les signaux et le moteur. Aucune donnée personnelle brute :
adresses, comptes et appareils y figurent sous forme de pseudonymes (HMAC)."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Context:
    """La tentative de connexion évaluée."""

    at: datetime
    account_hash: str | None
    ip_hash: str | None
    country: str | None
    lat: float | None
    lon: float | None
    browser: str
    os: str
    device_hash: str | None
    reputation_listed: bool | None


@dataclass(frozen=True)
class SuccessRecord:
    """Une connexion réussie passée (authentification complète)."""

    at: datetime
    ip_hash: str | None
    country: str | None
    lat: float | None
    lon: float | None
    browser: str
    os: str


@dataclass(frozen=True)
class History:
    """Ce que le moteur sait du compte et de l'adresse au moment de la décision."""

    successes: tuple  # SuccessRecord, du plus récent au plus ancien
    account_failures: int | None  # échecs récents du compte ; None si le compte est inconnu
    failed_accounts_for_ip: int | None  # comptes distincts en échec depuis cette adresse
    device_known: bool


@dataclass(frozen=True)
class SignalResult:
    id: str
    name: str
    fired: bool
    points: int
    available: bool  # False : donnée manquante ; jamais assimilé à « sûr »
    reason: str

    def as_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "fired": self.fired,
            "points": self.points,
            "available": self.available,
            "reason": self.reason,
        }


@dataclass(frozen=True)
class Decision:
    level: str
    score: int
    signals: tuple
    cold_start: bool
    floor_applied: bool
    policy_version: str

    def as_dict(self):
        return {
            "level": self.level,
            "score": self.score,
            "signals": [signal.as_dict() for signal in self.signals],
            "cold_start": self.cold_start,
            "floor_applied": self.floor_applied,
            "policy_version": self.policy_version,
        }
