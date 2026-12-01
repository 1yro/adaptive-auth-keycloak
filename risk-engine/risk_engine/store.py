"""Historique : interface de stockage et implémentation en mémoire.

L'implémentation en mémoire sert aux tests et, plus tard, au rejeu des simulations sans base ni
Keycloak. L'implémentation PostgreSQL est dans store_postgres.py.
"""

from abc import ABC, abstractmethod
from collections import defaultdict

from .model import SuccessRecord


class Store(ABC):
    @abstractmethod
    def successes(self, account_hash, since, limit=200) -> list:
        """Connexions réussies depuis `since`, la plus récente d'abord."""

    @abstractmethod
    def count_failures(self, account_hash, since) -> int:
        """Échecs du compte strictement après `since`."""

    @abstractmethod
    def count_failed_accounts_for_ip(self, ip_hash, since) -> int:
        """Comptes distincts en échec depuis cette adresse, après `since`."""

    @abstractmethod
    def device_known(self, account_hash, device_hash) -> bool:
        """Appareil enregistré après une connexion complète et non révoqué."""

    @abstractmethod
    def record_success(self, account_hash, record: SuccessRecord, device_hash):
        """Enregistre une connexion complète et, s'il est fourni, l'appareil."""

    @abstractmethod
    def record_failure(self, at, account_hash, ip_hash, country, browser, os):
        """Enregistre un échec de connexion ; le compte peut être absent."""

    @abstractmethod
    def record_decision(self, at, account_hash, decision):
        """Journalise une décision (explicabilité, mesures)."""

    @abstractmethod
    def revoke_devices(self, account_hash) -> int:
        """Révoque tous les appareils d'un compte."""

    @abstractmethod
    def purge(self, before) -> int:
        """Supprime ce qui est antérieur à `before` ; renvoie le nombre de lignes supprimées."""

    @abstractmethod
    def ping(self) -> bool:
        """La base répond."""


class MemoryStore(Store):
    """Stockage en mémoire, indexé par compte et par adresse : les requêtes ne parcourent plus tout
    l'historique (indispensable aux simulations de plusieurs milliers d'événements)."""

    def __init__(self):
        self.events = []  # dicts : outcome, at, account_hash, ip_hash, country, lat, lon, browser, os
        self.devices = {}  # (account_hash, device_hash) -> {"first_seen", "last_seen", "revoked"}
        self.decisions = []
        self._by_account = defaultdict(list)
        self._failures_by_ip = defaultdict(list)

    def _add(self, event):
        self.events.append(event)
        if event["account_hash"] is not None:
            self._by_account[event["account_hash"]].append(event)
        if event["outcome"] == "failure" and event["ip_hash"] is not None:
            self._failures_by_ip[event["ip_hash"]].append(event)

    def _reindex(self):
        self._by_account, self._failures_by_ip = defaultdict(list), defaultdict(list)
        for event in self.events:
            if event["account_hash"] is not None:
                self._by_account[event["account_hash"]].append(event)
            if event["outcome"] == "failure" and event["ip_hash"] is not None:
                self._failures_by_ip[event["ip_hash"]].append(event)

    def successes(self, account_hash, since, limit=200):
        rows = [e for e in self._by_account.get(account_hash, ()) if e["outcome"] == "success" and e["at"] >= since]
        rows.sort(key=lambda e: e["at"], reverse=True)
        return [
            SuccessRecord(e["at"], e["ip_hash"], e["country"], e["lat"], e["lon"], e["browser"], e["os"])
            for e in rows[:limit]
        ]

    def count_failures(self, account_hash, since):
        return sum(1 for e in self._by_account.get(account_hash, ()) if e["outcome"] == "failure" and e["at"] > since)

    def count_failed_accounts_for_ip(self, ip_hash, since):
        return len({e["account_hash"] for e in self._failures_by_ip.get(ip_hash, ())
                    if e["account_hash"] is not None and e["at"] > since})

    def device_known(self, account_hash, device_hash):
        device = self.devices.get((account_hash, device_hash))
        return device is not None and not device["revoked"]

    def record_success(self, account_hash, record, device_hash):
        self._add({"outcome": "success", "account_hash": account_hash, **_flat(record)})
        if device_hash is not None:
            current = self.devices.get((account_hash, device_hash))
            if current is None:
                self.devices[(account_hash, device_hash)] = {"first_seen": record.at, "last_seen": record.at, "revoked": False}
            elif not current["revoked"]:
                current["last_seen"] = max(current["last_seen"], record.at)

    def record_failure(self, at, account_hash, ip_hash, country, browser, os):
        self._add({
            "outcome": "failure", "at": at, "account_hash": account_hash, "ip_hash": ip_hash,
            "country": country, "lat": None, "lon": None, "browser": browser, "os": os,
        })

    def record_decision(self, at, account_hash, decision):
        self.decisions.append((at, account_hash, decision))

    def revoke_devices(self, account_hash):
        count = 0
        for (owner, _), device in self.devices.items():
            if owner == account_hash and not device["revoked"]:
                device["revoked"] = True
                count += 1
        return count

    def purge(self, before):
        removed = len(self.events) + len(self.decisions) + len(self.devices)
        self.events = [e for e in self.events if e["at"] >= before]
        self.decisions = [d for d in self.decisions if d[0] >= before]
        self.devices = {k: v for k, v in self.devices.items() if v["last_seen"] >= before}
        self._reindex()
        return removed - (len(self.events) + len(self.decisions) + len(self.devices))

    def ping(self):
        return True


def _flat(record):
    return {
        "at": record.at, "ip_hash": record.ip_hash, "country": record.country, "lat": record.lat,
        "lon": record.lon, "browser": record.browser, "os": record.os,
    }

