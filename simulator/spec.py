"""Spécification FIGÉE des scénarios (version « scenarios-v1 »).

Toute modification de ce fichier ou de generate.py change les jeux de données : elle impose une
nouvelle version et invalide les résultats obtenus avec la précédente. Les valeurs ci-dessous sont
des hypothèses de modélisation documentées dans docs/05-TESTS/Scénarios et jeux de données.md ;
elles ne sont pas des statistiques réelles.
"""

from datetime import datetime, timezone

VERSION = "scenarios-v1"

# Lundi 2 mars 2026, 00:00 UTC. Fixe : un jeu ne dépend jamais de l'heure d'exécution.
START = datetime(2026, 3, 2, tzinfo=timezone.utc)

# Pays simulés : (code, 2e octet des adresses 10.x.y.z, décalage horaire en heures, poids).
# Les plages sont celles des tables synthétiques du moteur (risk-engine/data).
COUNTRIES = (("FR", 10, 1, 0.5), ("US", 20, -5, 0.3), ("JP", 30, 9, 0.2))
UNLISTED_RANGE = (1, 120)  # 3e octet : adresses non listées
LISTED_RANGE = (129, 250)  # 3e octet : adresses listées comme abusives (Japon seulement)
LISTED_COUNTRY = "JP"

# (navigateur, système, poids) des appareils d'un utilisateur.
LAPTOPS = (("Chrome", "Windows", 4), ("Safari", "macOS", 3), ("Firefox", "Linux", 1))
PHONES = (("Chrome", "Android", 1), ("Safari", "iOS", 1))
USER_AGENTS = {
    ("Chrome", "Windows"): "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    ("Safari", "macOS"): "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
    ("Firefox", "Linux"): "Mozilla/5.0 (X11; Linux x86_64; rv:121.0) Gecko/20100101 Firefox/121.0",
    ("Chrome", "Android"): "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/120.0 Mobile Safari/537.36",
    ("Safari", "iOS"): "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Version/17.0 Mobile/15E148 Safari/604.1",
}
TOOL_AGENTS = ("curl/8.5.0", "python-requests/2.31.0")

# Habitudes des utilisateurs légitimes.
LOGINS_PER_DAY = ((0.4, 0.25), (0.8, 0.35), (1.2, 0.25), (2.0, 0.15))  # (moyenne, poids)
WEEKEND_FACTOR = 0.6
HABIT_HOURS = (8, 9, 12, 13, 19, 20, 21)  # heures locales
NIGHT_HOURS = (1, 2, 3, 4)
HOME_SHARE = 0.6  # connexions depuis le domicile ; le reste depuis le travail (week-end : domicile)

# Répartition des connexions légitimes (B4, heure de nuit, et B3b, via VPN, sont tirés séparément).
NIGHT_RATE = 0.035
SCENARIO_WEIGHTS = (("A1", 0.8675), ("B1", 0.02), ("B2", 0.07), ("B3a", 0.0075))
VPN_FOLLOWUP_RATE = 0.012  # après une connexion normale : une seconde, via un VPN, 20 min à 3 h plus tard (B3b)
PRIMARY_DEVICE_SHARE = 0.7
COOKIE_LOSS_RATE = 0.015  # cookie d'appareil effacé : l'appareil redevient inconnu
TYPO_RATE = 0.05
TYPO_RATE_NIGHT = 0.40
TRIP_DAYS = (1, 3)
MIN_TRAVEL_GAP_HOURS = 10  # B3a : au moins ce délai depuis la connexion précédente
VPN_GAP_HOURS = (1 / 3, 3)  # B3b : entre 20 min et 3 h après une connexion depuis le pays d'origine

# Attaques (phase de test seulement) : nombre de campagnes par scénario.
ATTACKS = {"C1": 20, "C2": 6, "C3": 60, "C4a": 30, "C4b": 15}
BRUTE_FORCE_ATTEMPTS = (25, 60)
BRUTE_FORCE_GAP_SECONDS = (0.5, 3.0)
STUFFING_TARGETS = 120
STUFFING_GHOST_SHARE = 0.15  # comptes inexistants dans la liste volée
STUFFING_REUSE_RATE = 0.04  # mots de passe réutilisés, donc corrects
STUFFING_GAP_SECONDS = (1.0, 4.0)
MIN_VICTIM_HISTORY = 5  # connexions réussies en échauffement pour être choisi comme victime

# Hypothèses de modélisation de la réponse humaine, utilisées par le rejeu et les métriques.
ATTACKER_HAS_SECOND_FACTOR = False
