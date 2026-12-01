"""Localisation approximative d'une adresse par une table CIDR locale (aucun service externe)."""

import csv
import ipaddress
import math
from dataclasses import dataclass
from pathlib import Path

EARTH_RADIUS_KM = 6371.0088


@dataclass(frozen=True)
class GeoInfo:
    country: str
    lat: float
    lon: float


def distance_km(lat1, lon1, lat2, lon2):
    """Distance orthodromique (haversine)."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta_phi, delta_lambda = phi2 - phi1, math.radians(lon2 - lon1)
    a = math.sin(delta_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))


def parse_ip(text):
    """Adresse IPv4 ou IPv6 valide, sinon None. Une IPv4 mappée en IPv6 est ramenée en IPv4."""
    if not isinstance(text, str):
        return None
    try:
        address = ipaddress.ip_address(text.strip())
    except ValueError:
        return None
    mapped = getattr(address, "ipv4_mapped", None)
    return mapped if mapped is not None else address


class GeoTable:
    def __init__(self, rows):
        # Le préfixe le plus long l'emporte.
        self._rows = sorted(rows, key=lambda row: row[0].prefixlen, reverse=True)

    @classmethod
    def from_csv(cls, path):
        rows = []
        with open(Path(path), encoding="utf-8", newline="") as handle:
            for line in csv.DictReader(handle):
                rows.append(
                    (ipaddress.ip_network(line["cidr"]), GeoInfo(line["country"], float(line["lat"]), float(line["lon"])))
                )
        return cls(rows)

    def lookup(self, address):
        if address is None:
            return None
        for network, info in self._rows:
            if address in network:
                return info
        return None
