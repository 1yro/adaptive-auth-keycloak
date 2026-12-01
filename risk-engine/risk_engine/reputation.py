"""Liste locale d'adresses réputées abusives (synthétique dans ce projet)."""

import ipaddress
from pathlib import Path


class ReputationList:
    def __init__(self, networks=()):
        self._networks = tuple(networks)

    @classmethod
    def from_file(cls, path):
        networks = []
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            line = line.split("#", 1)[0].strip()
            if line:
                networks.append(ipaddress.ip_network(line))
        return cls(networks)

    def contains(self, address):
        return address is not None and any(address in network for network in self._networks)
