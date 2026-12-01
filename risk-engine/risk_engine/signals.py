"""Les neuf signaux. Chacun reçoit (contexte, historique, politique, démarrage_à_froid) et renvoie
un SignalResult : déclenché ou non, points, et une raison lisible.

Une donnée manquante donne `available=False` : le signal ne compte pas, mais n'est jamais pris
pour « sûr » (il est listé dans la réponse). Jamais d'exception sur une entrée inattendue.
"""

from datetime import timezone

from .geo import distance_km
from .model import SignalResult

NAMES = {
    "S1": "Appareil inconnu",
    "S2": "Nouvelle adresse IP",
    "S3": "Pays inhabituel",
    "S4": "Déplacement impossible",
    "S5": "Heure inhabituelle",
    "S6": "Échecs récents sur le compte",
    "S7": "Échecs sur plusieurs comptes depuis la même IP",
    "S8": "Adresse réputée abusive",
    "S9": "Navigateur ou système nouveau",
}


def _result(signal_id, policy, fired, reason, available=True, points=None):
    earned = 0
    if fired:
        earned = policy.weights[signal_id] if points is None else points
    return SignalResult(signal_id, NAMES[signal_id], bool(fired), earned, available, reason)


def _unavailable(signal_id, policy, reason):
    return _result(signal_id, policy, False, reason, available=False)


def _not_enough_history(signal_id, policy):
    return _result(signal_id, policy, False, "historique insuffisant : signal neutralisé")


def s1_unknown_device(ctx, history, policy, cold):
    if history.device_known:
        return _result("S1", policy, False, "appareil déjà utilisé pour une connexion complète")
    reason = "aucun cookie d'appareil valide" if ctx.device_hash is None else "appareil inconnu ou révoqué"
    return _result("S1", policy, True, reason)


def s2_new_ip(ctx, history, policy, cold):
    if ctx.ip_hash is None:
        return _unavailable("S2", policy, "adresse IP absente ou illisible")
    if cold:
        return _not_enough_history("S2", policy)
    seen = {record.ip_hash for record in history.successes}
    if ctx.ip_hash in seen:
        return _result("S2", policy, False, "adresse déjà vue lors d'une connexion réussie")
    return _result("S2", policy, True, "adresse jamais vue lors d'une connexion réussie")


def s3_unusual_country(ctx, history, policy, cold):
    if ctx.country is None:
        return _unavailable("S3", policy, "pays inconnu pour cette adresse")
    if cold:
        return _not_enough_history("S3", policy)
    countries = {record.country for record in history.successes if record.country}
    if not countries:
        return _result("S3", policy, False, "aucun pays connu dans l'historique")
    if ctx.country in countries:
        return _result("S3", policy, False, f"pays {ctx.country} déjà vu")
    return _result("S3", policy, True, f"pays {ctx.country} absent de l'historique")


def s4_impossible_travel(ctx, history, policy, cold):
    if ctx.lat is None or ctx.lon is None:
        return _unavailable("S4", policy, "position inconnue pour cette adresse")
    last = next((r for r in history.successes if r.lat is not None and r.lon is not None), None)
    if last is None:
        return _result("S4", policy, False, "aucune connexion précédente localisée")
    kilometers = distance_km(last.lat, last.lon, ctx.lat, ctx.lon)
    # Au moins une minute : évite une division par zéro et un « téléportation » due à l'horloge.
    hours = max(abs((ctx.at - last.at).total_seconds()), 60.0) / 3600.0
    speed = kilometers / hours
    if kilometers >= policy.travel_min_km and speed > policy.travel_max_kmh:
        return _result("S4", policy, True, f"{kilometers:.0f} km en {hours * 60:.0f} min ({speed:.0f} km/h)")
    return _result("S4", policy, False, f"{kilometers:.0f} km en {hours * 60:.0f} min : plausible")


def _circular_hour_distance(a, b):
    delta = abs(a - b) % 24
    return min(delta, 24 - delta)


def s5_unusual_hour(ctx, history, policy, cold):
    if len(history.successes) < policy.hour_min_successes:
        return _not_enough_history("S5", policy)
    hour = ctx.at.astimezone(timezone.utc).hour
    observed = {record.at.astimezone(timezone.utc).hour for record in history.successes}
    nearest = min(_circular_hour_distance(hour, seen) for seen in observed)
    if nearest > policy.hour_tolerance:
        return _result("S5", policy, True, f"{hour} h UTC à {nearest} h de toute heure habituelle")
    return _result("S5", policy, False, f"{hour} h UTC proche d'une heure habituelle")


def s6_recent_failures(ctx, history, policy, cold):
    if history.account_failures is None:
        return _unavailable("S6", policy, "compte inconnu")
    count = history.account_failures
    if count <= 0:
        return _result("S6", policy, False, "aucun échec récent")
    points = min(policy.weights["S6"] * count, policy.s6_cap)
    return _result("S6", policy, True, f"{count} échec(s) depuis la dernière réussite", points=points)


def s7_ip_velocity(ctx, history, policy, cold):
    if ctx.ip_hash is None or history.failed_accounts_for_ip is None:
        return _unavailable("S7", policy, "adresse IP absente ou illisible")
    count = history.failed_accounts_for_ip
    if count >= policy.velocity_min_accounts:
        return _result("S7", policy, True, f"{count} comptes en échec depuis cette adresse")
    return _result("S7", policy, False, f"{count} compte(s) en échec depuis cette adresse")


def s8_ip_reputation(ctx, history, policy, cold):
    if ctx.reputation_listed is None:
        return _unavailable("S8", policy, "adresse IP absente ou illisible")
    if ctx.reputation_listed:
        return _result("S8", policy, True, "adresse présente dans la liste de réputation")
    return _result("S8", policy, False, "adresse absente de la liste de réputation")


def s9_new_client(ctx, history, policy, cold):
    if cold:
        return _not_enough_history("S9", policy)
    browsers = {record.browser for record in history.successes}
    systems = {record.os for record in history.successes}
    new = [label for label, value, seen in (("navigateur", ctx.browser, browsers), ("système", ctx.os, systems)) if value not in seen]
    if new:
        return _result("S9", policy, True, f"{' et '.join(new)} jamais vu")
    return _result("S9", policy, False, "navigateur et système déjà vus")


SIGNALS = (
    s1_unknown_device,
    s2_new_ip,
    s3_unusual_country,
    s4_impossible_travel,
    s5_unusual_hour,
    s6_recent_failures,
    s7_ip_velocity,
    s8_ip_reputation,
    s9_new_client,
)
