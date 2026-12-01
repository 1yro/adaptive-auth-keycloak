"""Décision : somme des signaux, niveaux, plancher de démarrage à froid. Fonction pure."""

from .model import Decision
from .signals import SIGNALS


def evaluate(context, history, policy) -> Decision:
    cold = len(history.successes) < policy.cold_start_successes
    results = tuple(signal(context, history, policy, cold) for signal in SIGNALS)
    score = min(100, sum(result.points for result in results))
    fired = {result.id for result in results if result.fired}

    if score >= policy.critical and fired & {"S7", "S8"}:
        # Le blocage exige un indice d'attaque : un voyageur légitime cumule d'autres signaux.
        level = "critical"
    elif score >= policy.high:
        level = "high"
    elif score >= policy.moderate:
        level = "moderate"
    else:
        level = "low"

    floor_applied = cold and level == "low"
    if floor_applied:
        level = "moderate"  # pas assez d'historique pour juger : une vérification supplémentaire
    return Decision(level, score, results, cold, floor_applied, policy.version)
