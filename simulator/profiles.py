"""Variantes de population, définies une fois pour toutes (version « scenarios-v1 »).

Une variante ne remplace jamais la population de référence : elle remplace certaines constantes de
spec.py le temps de la génération (`generate.build_dataset(..., overrides=...)`), et le manifeste
du jeu la mentionne. La variante « nomades » sert à éprouver la robustesse au taux de faux positifs :
davantage d'appareils neufs, de voyages, de VPN, de connexions nocturnes et de cookies perdus.
"""

from . import spec

NOMADES = {
    "COOKIE_LOSS_RATE": spec.COOKIE_LOSS_RATE * 3,
    "VPN_FOLLOWUP_RATE": spec.VPN_FOLLOWUP_RATE * 3,
    "NIGHT_RATE": spec.NIGHT_RATE * 3,
    "SCENARIO_WEIGHTS": (("A1", 0.8675), ("B1", 0.06), ("B2", 0.14), ("B3a", 0.0225)),
}

PROFILES = {"reference": {}, "nomades": NOMADES}
