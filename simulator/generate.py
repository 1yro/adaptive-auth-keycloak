"""Générateur de jeux de données synthétiques étiquetés (spec.py, version « scenarios-v1 »).

Un jeu = des tentatives de connexion ordonnées dans le temps, légitimes (A1, B1 à B4) ou
d'attaque (C1 à C4b), avec la vérité terrain de chaque ligne. Aucun appel au moteur ici : le
jeu est indépendant de la politique de risque, ce qui permet de le figer avant tout réglage.
"""

import hashlib
import json
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path

from . import spec
from .rng import Rand


@dataclass
class Device:
    id: str
    browser: str
    os: str


@dataclass
class Profile:
    name: str
    country: str
    second: int
    offset: int
    home_ip: str
    work_ip: str
    devices: list
    habits: list
    rate: float
    trip: dict | None = None
    history: int = 0  # connexions légitimes réussies pendant l'échauffement
    extra: dict = field(default_factory=dict)


def make_ip(r, second, listed=False):
    low, high = spec.LISTED_RANGE if listed else spec.UNLISTED_RANGE
    return f"10.{second}.{r.between(low, high)}.{r.between(1, 250)}"


def other_country(r, home_code):
    code, second, offset = r.weighted([((c, s, o), w) for c, s, o, w in spec.COUNTRIES if c != home_code])
    return code, second, offset


def user_agent(device):
    return spec.USER_AGENTS[(device.browser, device.os)]


def new_device(r, name, index, phone):
    pool = spec.PHONES if phone else spec.LAPTOPS
    browser, system = r.weighted([((b, o), w) for b, o, w in pool])
    return Device(f"dev-{name}-{index}", browser, system)


def make_profile(r, index):
    name = f"u{index:04d}"
    code, second, offset = r.weighted([((c, s, o), w) for c, s, o, w in spec.COUNTRIES])
    rate = r.weighted(list(spec.LOGINS_PER_DAY))
    devices = [new_device(r, name, 0, phone=False)]
    if r.chance(0.8):
        devices.append(new_device(r, name, 1, phone=True))
    return Profile(
        name=name, country=code, second=second, offset=offset,
        home_ip=make_ip(r, second), work_ip=make_ip(r, second),
        devices=devices, habits=r.sample(list(spec.HABIT_HOURS), 2), rate=rate,
    )


class Builder:
    def __init__(self):
        self.rows = []
        self.sequence = 0

    def add(self, when, **fields):
        self.rows.append((when, self.sequence, fields))
        self.sequence += 1


def occurrences(r, profile, total_days):
    """Instants de connexion d'un utilisateur : heures d'habitude, de nuit (B4), ou via VPN (B3b)."""
    found = []
    end = spec.START + timedelta(days=total_days)
    for day in range(total_days):
        weekday = (spec.START.weekday() + day) % 7
        mean = profile.rate * (spec.WEEKEND_FACTOR if weekday >= 5 else 1.0)
        for _ in range(r.poisson(mean)):
            night = r.chance(spec.NIGHT_RATE)
            if night:
                hour = r.pick(spec.NIGHT_HOURS)
            else:
                hour = r.pick(profile.habits)
                if r.chance(0.2):
                    hour += r.pick((-1, 1))
            when = spec.START + timedelta(
                days=day, hours=hour - profile.offset, minutes=r.below(60), seconds=r.below(60))
            if not spec.START <= when < end:
                continue
            found.append((when, "night" if night else "normal"))
            if not night and r.chance(spec.VPN_FOLLOWUP_RATE):
                later = when + timedelta(minutes=r.between(20, 180), seconds=r.below(60))
                if later < end:
                    found.append((later, "vpn"))
    found.sort(key=lambda item: item[0])
    return found


def usual_device(r, profile):
    others = profile.devices[1:]
    if not others or r.chance(spec.PRIMARY_DEVICE_SHARE):
        return profile.devices[0]
    return r.pick(others)


def usual_ip(r, profile, when):
    weekend = when.weekday() >= 5
    return profile.home_ip if weekend or r.chance(spec.HOME_SHARE) else profile.work_ip


def legit_events(r, profile, total_days, builder):
    last_when, last_country = None, profile.country
    for when, kind in occurrences(r, profile, total_days):
        gap = None if last_when is None else (when - last_when).total_seconds() / 3600
        scenario, trip_continues = None, False
        if profile.trip is not None:
            if when < profile.trip["until"] or (gap is not None and gap < spec.MIN_TRAVEL_GAP_HOURS):
                scenario, trip_continues = "B3a", True  # encore en déplacement
            else:
                profile.trip = None
                last_country = profile.country
        if scenario is None:
            if kind == "night":
                scenario = "B4"
            elif kind == "vpn":
                # Valable seulement si la connexion précédente est bien récente et locale.
                ok = (gap is not None and spec.VPN_GAP_HOURS[0] <= gap <= spec.VPN_GAP_HOURS[1]
                      and last_country == profile.country)
                scenario = "B3b" if ok else "A1"
            else:
                scenario = r.weighted(list(spec.SCENARIO_WEIGHTS))
                if scenario == "B3a" and (gap is None or gap < spec.MIN_TRAVEL_GAP_HOURS):
                    scenario = "A1"

        cookie_lost = False
        if scenario == "A1":
            device, ip = usual_device(r, profile), usual_ip(r, profile, when)
            cookie_lost = r.chance(spec.COOKIE_LOSS_RATE)
        elif scenario == "B1":
            device = new_device(r, profile.name, len(profile.devices), phone=r.chance(0.5))
            profile.devices.append(device)
            ip = usual_ip(r, profile, when)
        elif scenario == "B2":
            device, ip = usual_device(r, profile), make_ip(r, profile.second)
        elif scenario == "B3a":
            device = profile.devices[0] if not trip_continues else usual_device(r, profile)
            if not trip_continues:
                code, second, _ = other_country(r, profile.country)
                profile.trip = {
                    "country": code, "ip": make_ip(r, second),
                    "until": when + timedelta(days=r.between(*spec.TRIP_DAYS)),
                }
                last_country = code
            ip = profile.trip["ip"]
        elif scenario == "B3b":
            device = profile.devices[0]
            _, second, _ = other_country(r, profile.country)
            ip = make_ip(r, second)
            last_country = "VPN"
        else:  # B4
            device, ip = usual_device(r, profile), profile.home_ip

        typos = 0
        if r.chance(spec.TYPO_RATE_NIGHT if scenario == "B4" else spec.TYPO_RATE):
            typos = r.between(1, 2)
        base = dict(username=profile.name, actor="owner", label="legit", scenario=scenario, campaign=None,
                    ip=ip, user_agent=user_agent(device), device_id=device.id, steal_device_of=None)
        moment = when
        for _ in range(typos):
            moment -= timedelta(seconds=r.between(6, 25))
            builder.add(moment, cookie_lost=False, password_ok=False, **base)
        builder.add(when, cookie_lost=cookie_lost, password_ok=True, **base)
        last_when = when


def habit_time(r, profile, warmup_days, test_days):
    day = warmup_days + r.below(test_days)
    hour = r.pick(profile.habits)
    when = spec.START + timedelta(days=day, hours=hour - profile.offset, minutes=r.below(60), seconds=r.below(60))
    first, end = spec.START + timedelta(days=warmup_days), spec.START + timedelta(days=warmup_days + test_days)
    if when < first:  # le décalage horaire a reculé l'instant avant le début du test
        when += timedelta(days=1)
    elif when >= end:
        when -= timedelta(days=1)
    return when


def window_time(r, warmup_days, test_days, margin_seconds):
    span = test_days * 86400 - margin_seconds
    return spec.START + timedelta(days=warmup_days, seconds=r.below(max(1, span)))


def attack_events(r, profiles, builder, warmup_days, test_days, listed_fraction, counts):
    victims = [p for p in profiles if p.history >= spec.MIN_VICTIM_HISTORY]
    if not victims:
        raise ValueError("aucun utilisateur avec assez d'historique pour servir de victime")
    generic_agents = spec.TOOL_AGENTS + (spec.USER_AGENTS[("Chrome", "Windows")],)

    def attacker_ip(listed):
        code = spec.LISTED_COUNTRY
        second = next(s for c, s, _, _ in spec.COUNTRIES if c == code)
        return make_ip(r, second, listed=listed)

    def event(when, victim_name, scenario, campaign, ip, agent, ok, steal=None):
        builder.add(when, username=victim_name, actor="attacker", label="attack", scenario=scenario,
                    campaign=campaign, ip=ip, user_agent=agent, device_id=None, steal_device_of=steal,
                    cookie_lost=False, password_ok=ok)

    for k in range(counts.get("C1", 0)):  # force brute : le dernier essai tombe juste
        victim, agent = r.pick(victims), r.pick(generic_agents)
        ip = attacker_ip(r.chance(listed_fraction))
        attempts = r.between(*spec.BRUTE_FORCE_ATTEMPTS)
        when = window_time(r, warmup_days, test_days, 300)
        for n in range(attempts):
            event(when, victim.name, "C1", f"C1-{k:02d}", ip, agent, n == attempts - 1)
            when += timedelta(milliseconds=int(r.uniform(*spec.BRUTE_FORCE_GAP_SECONDS) * 1000))

    for k in range(counts.get("C2", 0)):  # credential stuffing : un essai par compte
        ip, agent = attacker_ip(r.chance(listed_fraction)), r.pick(generic_agents)
        existing = min(len(profiles), round(spec.STUFFING_TARGETS * (1 - spec.STUFFING_GHOST_SHARE)))
        targets = [(p.name, True) for p in r.sample(profiles, existing)]
        targets += [(f"ghost-{k:02d}-{i:03d}", False) for i in range(spec.STUFFING_TARGETS - existing)]
        when = window_time(r, warmup_days, test_days, 1200)
        for name, exists in r.shuffled(targets):
            event(when, name, "C2", f"C2-{k:02d}", ip, agent, exists and r.chance(spec.STUFFING_REUSE_RATE))
            when += timedelta(milliseconds=int(r.uniform(*spec.STUFFING_GAP_SECONDS) * 1000))

    for k in range(counts.get("C3", 0)):  # mot de passe volé, contexte nouveau
        victim = r.pick(victims)
        if r.chance(listed_fraction):
            ip = attacker_ip(listed=True)
        else:
            _, second, _ = other_country(r, victim.country)
            ip = make_ip(r, second)
        agent = r.pick(tuple(spec.USER_AGENTS.values()) + spec.TOOL_AGENTS)
        event(window_time(r, warmup_days, test_days, 1), victim.name, "C3", f"C3-{k:02d}", ip, agent, True)

    for k in range(counts.get("C4a", 0)):  # contexte imité : même pays, même navigateur, même heure
        victim = r.pick(victims)
        event(habit_time(r, victim, warmup_days, test_days), victim.name, "C4a", f"C4a-{k:02d}",
              make_ip(r, victim.second), user_agent(victim.devices[0]), True)

    for k in range(counts.get("C4b", 0)):  # cookie d'appareil volé, même adresse que la victime
        victim = r.pick(victims)
        event(habit_time(r, victim, warmup_days, test_days), victim.name, "C4b", f"C4b-{k:02d}",
              victim.home_ip, user_agent(victim.devices[0]), True, steal=victim.devices[0].id)


@contextmanager
def overridden(overrides):
    """Remplace des constantes de spec.py le temps de la génération, puis les restaure."""
    unknown = [name for name in overrides if not hasattr(spec, name)]
    if unknown:
        raise ValueError(f"constantes inconnues : {', '.join(unknown)}")
    saved = {name: getattr(spec, name) for name in overrides}
    try:
        for name, value in overrides.items():
            setattr(spec, name, value)
        yield
    finally:
        for name, value in saved.items():
            setattr(spec, name, value)


def build_dataset(seed, users=200, warmup_days=30, test_days=14, listed_fraction=0.3, attacks=None, overrides=None):
    """Renvoie (événements, manifeste). Même graine et mêmes paramètres : mêmes octets."""
    with overridden(overrides or {}):
        return _build(seed, users, warmup_days, test_days, listed_fraction, attacks, overrides or {})


def _build(seed, users, warmup_days, test_days, listed_fraction, attacks, overrides):
    counts = dict(spec.ATTACKS if attacks is None else attacks)
    r = Rand(seed)
    profiles = [make_profile(r, index) for index in range(users)]
    builder = Builder()
    total_days = warmup_days + test_days
    for profile in profiles:
        legit_events(r, profile, total_days, builder)

    test_start = spec.START + timedelta(days=warmup_days)
    successes = Counter(fields["username"] for when, _, fields in builder.rows
                        if fields["password_ok"] and when < test_start)
    for profile in profiles:
        profile.history = successes[profile.name]
    attack_events(r, profiles, builder, warmup_days, test_days, listed_fraction, counts)

    events = []
    for number, (when, _, fields) in enumerate(sorted(builder.rows, key=lambda row: (row[0], row[1]))):
        events.append({
            "id": number,
            "t": when.isoformat(timespec="milliseconds"),
            "phase": "warmup" if when < test_start else "test",
            **fields,
        })
    manifest = {
        "version": spec.VERSION, "seed": seed, "users": users, "warmup_days": warmup_days,
        "test_days": test_days, "listed_fraction": listed_fraction, "attacks": counts,
        "overrides": json.loads(json.dumps(overrides, sort_keys=True)),
        "attacker_has_second_factor": spec.ATTACKER_HAS_SECOND_FACTOR,
        "events": len(events),
        "by_phase": dict(sorted(Counter(e["phase"] for e in events).items())),
        "by_scenario": dict(sorted(Counter(e["scenario"] for e in events).items())),
        "events_sha256": digest(events),
        "generator_sha256": generator_fingerprint(),
    }
    return events, manifest


CRLF, LF = bytes((13, 10)), bytes((10,))


def generator_fingerprint():
    """Empreinte du code qui fait le jeu (rng, spec, generate) : toute modification est visible."""
    folder = Path(__file__).resolve().parent
    content = b"".join((folder / name).read_bytes().replace(CRLF, LF) for name in ("rng.py", "spec.py", "generate.py", "profiles.py"))
    return hashlib.sha256(content).hexdigest()


def dumps(event):
    return json.dumps(event, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def digest(events):
    return hashlib.sha256(("\n".join(dumps(e) for e in events) + "\n").encode("ascii")).hexdigest()


def write_events(path, events):
    with open(path, "w", encoding="ascii", newline="\n") as handle:
        for event in events:
            handle.write(dumps(event) + "\n")


def read_events(path):
    with open(path, encoding="ascii") as handle:
        return [json.loads(line) for line in handle if line.strip()]
