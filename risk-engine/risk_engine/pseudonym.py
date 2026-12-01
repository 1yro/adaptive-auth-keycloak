"""Pseudonymisation par HMAC-SHA256 : une adresse, un compte ou un appareil ne sont jamais stockés
en clair. Un pseudonyme reste une donnée personnelle (RGPD) : ce n'est pas une anonymisation."""

import hashlib
import hmac
import re

MIN_KEY_BYTES = 32
_DEVICE_TOKEN = re.compile(r"^[A-Za-z0-9_-]{16,128}$")


class Pseudonymizer:
    def __init__(self, key: bytes):
        if len(key) < MIN_KEY_BYTES:
            raise ValueError(f"clé de pseudonymisation trop courte (minimum {MIN_KEY_BYTES} octets)")
        self._key = key

    def _digest(self, domain: str, value: str) -> str:
        # Le domaine empêche qu'une adresse et un compte identiques produisent le même pseudonyme.
        return hmac.new(self._key, f"{domain}\x00{value}".encode("utf-8"), hashlib.sha256).hexdigest()

    def ip(self, address: str) -> str:
        return self._digest("ip", address)

    def account(self, username: str) -> str | None:
        normalized = username.strip().lower()[:255] if isinstance(username, str) else ""
        return self._digest("account", normalized) if normalized else None

    def device(self, token) -> str | None:
        """Un jeton mal formé vient du navigateur, donc d'un tiers : il est traité comme absent."""
        if not isinstance(token, str) or not _DEVICE_TOKEN.match(token):
            return None
        return self._digest("device", token)
