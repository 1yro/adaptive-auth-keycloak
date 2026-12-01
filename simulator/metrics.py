"""Mesures définies par le protocole d'évaluation (docs/05-TESTS/Protocole d'évaluation.md).

Unités : la tentative dont le mot de passe est correct. Une tentative au mot de passe erroné est
arrêtée par le mot de passe dans toutes les configurations et n'atteint jamais l'évaluation du
risque : elle n'entre ni dans les positifs ni dans les négatifs.

- légitime : « sollicitée » = second facteur demandé ; « bloquée » = refus (risque critique ou verrouillage) ;
- attaque : « réussie » = session obtenue ; « détectée » = sollicitée ou bloquée.
"""

import math
from collections import defaultdict

PROMPT_SECONDS = 15  # HYPOTHÈSE de coût d'un second facteur, sans mesure derrière (voir la note)


def wilson(successes, total, z=1.96):
    """Intervalle de confiance de Wilson à 95 % (borne basse, borne haute)."""
    if total == 0:
        return (None, None)
    p = successes / total
    denominator = 1 + z * z / total
    center = (p + z * z / (2 * total)) / denominator
    margin = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denominator
    return (max(0.0, center - margin), min(1.0, center + margin))


def rate(successes, total):
    low, high = wilson(successes, total)
    return {"k": successes, "n": total, "rate": None if total == 0 else successes / total, "ci95": [low, high]}


def summarize(events, outcomes, phase="test"):
    """Mesures d'une configuration sur une phase (test par défaut). `outcomes` : une liste de la
    configuration, alignée sur les identifiants de `events`."""
    by_id = {e["id"]: e for e in events}
    legit = {"credentialed": 0, "challenged": 0, "blocked": 0, "alerted": 0, "lost": 0}
    attack = {"opportunities": 0, "succeeded": 0, "detected": 0, "blocked": 0}
    per_scenario = defaultdict(lambda: defaultdict(int))
    campaigns = defaultdict(lambda: {"opportunities": 0, "succeeded": 0})

    for item in outcomes:
        event = by_id[item["id"]]
        if event["phase"] != phase or not event["password_ok"]:
            continue
        alerted = item["challenged"] or item["blocked"]
        row = per_scenario[event["scenario"]]
        row["n"] += 1
        row["alerted"] += alerted
        row["blocked"] += item["blocked"]
        row["succeeded"] += item["success"]
        if event["label"] == "legit":
            legit["credentialed"] += 1
            legit["challenged"] += item["challenged"]
            legit["blocked"] += item["blocked"]
            legit["alerted"] += alerted
            legit["lost"] += not item["success"]
        else:
            attack["opportunities"] += 1
            attack["succeeded"] += item["success"]
            attack["detected"] += alerted
            attack["blocked"] += item["blocked"]
            entry = campaigns[event["campaign"]]
            entry["opportunities"] += 1
            entry["succeeded"] += item["success"]

    true_alerts, false_alerts = attack["detected"], legit["alerted"]
    prompts = legit["challenged"] / legit["credentialed"] * 100 if legit["credentialed"] else None
    result = {
        "legit": {**legit,
                  "false_positive_challenged": rate(legit["alerted"], legit["credentialed"]),
                  "false_positive_blocked": rate(legit["blocked"], legit["credentialed"]),
                  "prompts_per_100_logins": prompts,
                  "assumed_extra_seconds_per_100_logins": None if prompts is None else prompts * PROMPT_SECONDS},
        "attack": {**attack,
                   "false_negative": rate(attack["succeeded"], attack["opportunities"]),
                   "detection": rate(attack["detected"], attack["opportunities"]),
                   "campaigns_compromised": rate(
                       sum(1 for c in campaigns.values() if c["succeeded"]), len(campaigns))},
        "precision": rate(true_alerts, true_alerts + false_alerts),
        "recall": rate(true_alerts, attack["opportunities"]),
        "prevalence": rate(attack["opportunities"], attack["opportunities"] + legit["credentialed"]),
        "per_scenario": {name: dict(values) for name, values in sorted(per_scenario.items())},
    }
    return result


def pool(summaries):
    """Cumule plusieurs résumés (une graine chacun) : somme des comptes, taux recalculés sur le total."""
    legit = {key: sum(s["legit"][key] for s in summaries) for key in ("credentialed", "challenged", "blocked", "alerted", "lost")}
    attack = {key: sum(s["attack"][key] for s in summaries) for key in ("opportunities", "succeeded", "detected", "blocked")}
    campaigns = (sum(s["attack"]["campaigns_compromised"]["k"] for s in summaries),
                 sum(s["attack"]["campaigns_compromised"]["n"] for s in summaries))
    scenarios = defaultdict(lambda: defaultdict(int))
    for s in summaries:
        for name, row in s["per_scenario"].items():
            for key, value in row.items():
                scenarios[name][key] += value
    prompts = legit["challenged"] / legit["credentialed"] * 100 if legit["credentialed"] else None
    true_alerts = attack["detected"]
    return {
        "legit": {**legit,
                  "false_positive_challenged": rate(legit["alerted"], legit["credentialed"]),
                  "false_positive_blocked": rate(legit["blocked"], legit["credentialed"]),
                  "prompts_per_100_logins": prompts,
                  "assumed_extra_seconds_per_100_logins": None if prompts is None else prompts * PROMPT_SECONDS},
        "attack": {**attack,
                   "false_negative": rate(attack["succeeded"], attack["opportunities"]),
                   "detection": rate(attack["detected"], attack["opportunities"]),
                   "campaigns_compromised": rate(*campaigns)},
        "precision": rate(true_alerts, true_alerts + legit["alerted"]),
        "recall": rate(true_alerts, attack["opportunities"]),
        "prevalence": rate(attack["opportunities"], attack["opportunities"] + legit["credentialed"]),
        "per_scenario": {name: dict(row) for name, row in sorted(scenarios.items())},
    }


def format_table(summaries):
    """Tableau lisible : une colonne par configuration. `summaries` : {config: résumé}."""
    def pct(item):
        value = item["rate"]
        return "n/a" if value is None else f"{value * 100:5.1f} % ({item['k']}/{item['n']})"

    rows = [
        ("Légitimes sollicités ou bloqués", lambda s: pct(s["legit"]["false_positive_challenged"])),
        ("Légitimes bloqués", lambda s: pct(s["legit"]["false_positive_blocked"])),
        ("Sollicitations pour 100 connexions", lambda s: "n/a" if s["legit"]["prompts_per_100_logins"] is None
         else f"{s['legit']['prompts_per_100_logins']:.1f}"),
        ("Attaques réussies (FNR)", lambda s: pct(s["attack"]["false_negative"])),
        ("Attaques détectées", lambda s: pct(s["attack"]["detection"])),
        ("Campagnes compromises", lambda s: pct(s["attack"]["campaigns_compromised"])),
        ("Précision", lambda s: pct(s["precision"])),
    ]
    names = list(summaries)
    width = max(len(label) for label, _ in rows) + 2
    lines = ["".ljust(width) + "".join(name.ljust(26) for name in names)]
    for label, getter in rows:
        lines.append(label.ljust(width) + "".join(getter(summaries[name]).ljust(26) for name in names))
    return "\n".join(lines)
