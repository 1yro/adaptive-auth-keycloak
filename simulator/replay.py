"""Rejeu d'un jeu d'événements selon une configuration de sécurité (C0 à C3).

Le rejeu calcule, pour chaque tentative, ce que la configuration aurait fait. Hypothèses de
modélisation (docs/05-TESTS/Scénarios et jeux de données.md) :
- le propriétaire possède toujours son second facteur et le saisit sans erreur ;
- l'attaquant n'a jamais le second facteur (spec.ATTACKER_HAS_SECOND_FACTOR) ;
- C1 reproduit les réglages et la documentation de la détection de force brute de Keycloak
  (modèle fidèle aux paramètres documentés, pas au code de Keycloak) ;
- C3 emploie le VRAI cœur du moteur de risque (même code que le service), avec un historique en
  mémoire, une horloge simulée et la politique donnée.
"""

import hashlib
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "risk-engine"))

from risk_engine.geo import GeoTable  # noqa: E402
from risk_engine.policy import load_policy  # noqa: E402
from risk_engine.pseudonym import Pseudonymizer  # noqa: E402
from risk_engine.reputation import ReputationList  # noqa: E402
from risk_engine.service import RiskService  # noqa: E402
from risk_engine.store import MemoryStore  # noqa: E402

from . import spec  # noqa: E402

CONFIGS = ("C0", "C1", "C2", "C3")
DEFAULT_POLICY = ROOT / "risk-engine" / "policy" / "default.json"
SIMULATION_KEY = b"simulation-key-0123456789abcdef!!"


def parse_time(text):
    return datetime.fromisoformat(text)


def token(device_id, generation):
    """Jeton d'appareil déterministe (Keycloak en tire un au hasard à chaque nouvel appareil)."""
    return hashlib.sha256(f"{device_id}:{generation}".encode()).hexdigest()[:43]


class KeycloakLockModel:
    """Détection de force brute, réglages du realm : 10 échecs, attente de 60 s par tranche de 10
    (maximum 900 s), verrouillage rapide de 60 s si deux échecs sont séparés de moins d'une seconde,
    compteur remis à zéro par une réussite ou après 12 h."""

    FAILURE_FACTOR, WAIT_INCREMENT, MAX_WAIT, QUICK_SECONDS, QUICK_WAIT = 10, 60, 900, 1.0, 60
    RESET = timedelta(hours=12)

    def __init__(self):
        self.state = {}

    @staticmethod
    def tracked(username):
        return not username.startswith("ghost-")  # un compte inexistant ne se verrouille pas

    def locked(self, username, when):
        entry = self.state.get(username)
        return bool(entry and entry["until"] is not None and when < entry["until"])

    def failure(self, username, when):
        if not self.tracked(username):
            return
        entry = self.state.setdefault(username, {"count": 0, "last": None, "until": None})
        if entry["last"] is not None and when - entry["last"] > self.RESET:
            entry["count"] = 0
        entry["count"] += 1
        if entry["last"] is not None and (when - entry["last"]).total_seconds() < self.QUICK_SECONDS:
            entry["until"] = max(entry["until"] or when, when + timedelta(seconds=self.QUICK_WAIT))
        if entry["count"] >= self.FAILURE_FACTOR:
            wait = min(self.MAX_WAIT, self.WAIT_INCREMENT * (entry["count"] // self.FAILURE_FACTOR))
            entry["until"] = max(entry["until"] or when, when + timedelta(seconds=wait))
        entry["last"] = when

    def success(self, username):
        self.state.pop(username, None)


def outcome(event, config, **fields):
    base = {
        "id": event["id"], "config": config, "password_ok": event["password_ok"], "evaluated": False,
        "level": None, "score": None, "fired": [], "challenged": False, "blocked": False,
        "success": False, "reason": None,
    }
    base.update(fields)
    return base


def replay_c0(events):
    return [outcome(e, "C0", success=e["password_ok"], reason="allowed" if e["password_ok"] else "password_wrong")
            for e in events]


def replay_c1(events):
    lock, results = KeycloakLockModel(), []
    for e in events:
        when = parse_time(e["t"])
        if lock.locked(e["username"], when):
            results.append(outcome(e, "C1", blocked=True, reason="locked"))
        elif e["password_ok"]:
            lock.success(e["username"])
            results.append(outcome(e, "C1", success=True, reason="allowed"))
        else:
            lock.failure(e["username"], when)
            results.append(outcome(e, "C1", reason="password_wrong"))
    return results


def replay_c2(events):
    results = []
    for e in events:
        if not e["password_ok"]:
            results.append(outcome(e, "C2", reason="password_wrong"))
        else:
            owner = e["actor"] == "owner" or spec.ATTACKER_HAS_SECOND_FACTOR
            results.append(outcome(e, "C2", challenged=True, success=owner,
                                   reason="mfa_ok" if owner else "mfa_failed"))
    return results


def make_service(policy_path=DEFAULT_POLICY, policy=None):
    return RiskService(
        MemoryStore(), policy if policy is not None else load_policy(policy_path),
        GeoTable.from_csv(ROOT / "risk-engine" / "data" / "geo-lab.csv"),
        ReputationList.from_file(ROOT / "risk-engine" / "data" / "reputation-lab.txt"),
        Pseudonymizer(SIMULATION_KEY),
    )


def replay_c3(events, policy_path=DEFAULT_POLICY, policy=None, service=None):
    """Flux adaptatif : mot de passe, puis niveau du moteur ; la connexion complète entre dans
    l'historique, l'appareil n'étant mémorisé qu'à risque faible ou modéré (ADR-004)."""
    service = service if service is not None else make_service(policy_path, policy)
    cookie = {}  # device_id -> génération du jeton présent dans le navigateur, ou None
    issued = {}  # device_id -> nombre de jetons émis
    results = []
    for e in events:
        when = parse_time(e["t"])
        device = e["device_id"]
        if e["cookie_lost"] and device:
            cookie[device] = None
        if not e["password_ok"]:
            service.record_failure(e["username"], e["ip"], e["user_agent"], when)
            results.append(outcome(e, "C3", reason="password_wrong"))
            continue

        presented = None
        if device and cookie.get(device) is not None:
            presented = token(device, cookie[device])
        elif e["steal_device_of"] and cookie.get(e["steal_device_of"]) is not None:
            presented = token(e["steal_device_of"], cookie[e["steal_device_of"]])

        decision = service.evaluate(e["username"], e["ip"], e["user_agent"], presented, when)
        fired = [s.id for s in decision.signals if s.fired]
        common = dict(evaluated=True, level=decision.level, score=decision.score, fired=fired)
        owner = e["actor"] == "owner" or spec.ATTACKER_HAS_SECOND_FACTOR

        if decision.level == "critical":
            results.append(outcome(e, "C3", blocked=True, reason="critical", **common))
            continue
        challenged = decision.level in ("moderate", "high")
        if challenged and not owner:
            results.append(outcome(e, "C3", challenged=True, reason="mfa_failed", **common))
            continue

        remembered = None
        if device and decision.level in ("low", "moderate"):
            if decision.level == "moderate" or cookie.get(device) is None:
                issued[device] = issued.get(device, 0) + 1
                cookie[device] = issued[device]
            remembered = token(device, cookie[device])
        service.record_success(e["username"], e["ip"], e["user_agent"], remembered, when)
        results.append(outcome(e, "C3", challenged=challenged, success=True,
                               reason="mfa_ok" if challenged else "allowed", **common))
    return results


def replay(events, config, policy_path=DEFAULT_POLICY, policy=None):
    if config == "C0":
        return replay_c0(events)
    if config == "C1":
        return replay_c1(events)
    if config == "C2":
        return replay_c2(events)
    if config == "C3":
        return replay_c3(events, policy_path, policy)
    raise ValueError(f"configuration inconnue : {config}")


def write_outcomes(path, outcomes):
    with open(path, "w", encoding="ascii", newline="\n") as handle:
        for item in outcomes:
            handle.write(json.dumps(item, sort_keys=True, separators=(",", ":")) + "\n")
