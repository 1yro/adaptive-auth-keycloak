"""Calibration des poids et seuils, selon le pré-enregistrement
(docs/05-TESTS/Pré-enregistrement de la campagne.md). Elle n'emploie QUE les graines de calibration.

    python -m simulator.calibrate --out simulator/results/phase10 --write-policy risk-engine/policy/calibrated-v1.json

Tous les essais sont journalisés dans calibration-trials.jsonl, y compris les mauvais.
"""

import argparse
import json
import sys
import time
from pathlib import Path

from . import generate, metrics
from .replay import DEFAULT_POLICY, replay_c3
from .rng import Rand

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "risk-engine"))
from risk_engine.policy import SIGNAL_IDS, parse_policy  # noqa: E402

SEEDS = (101, 102, 103)
LISTED_FRACTIONS = (0.3, 0.0)
MULTIPLIERS = (0, 0.5, 1, 1.5, 2)
THRESHOLD_GRID = {"moderate": (20, 25, 30, 35, 40), "high": (50, 60, 70), "critical": (75, 85, 95)}
RANDOM_TRIALS = 60
SEARCH_SEED = 7
ALERT_MAX = 0.08  # légitimes sollicités ou bloqués
BLOCK_MAX = 0.005  # légitimes bloqués
BIN = 0.005  # paliers de comparaison du taux d'attaques réussies

BASE = json.loads(DEFAULT_POLICY.read_text(encoding="utf-8"))
DEFAULT_WEIGHTS = dict(BASE["weights"])
DEFAULT_THRESHOLDS = dict(BASE["thresholds"])


def scaled(weight, multiplier):
    return min(100, int(weight * multiplier + 0.5))


def build_policy(weights, thresholds, version="trial"):
    data = json.loads(json.dumps(BASE))
    data["version"], data["weights"], data["thresholds"] = version, dict(weights), dict(thresholds)
    return parse_policy(data)


def datasets():
    """Six jeux appariés : trois graines, avec et sans adresses d'attaque listées."""
    return [generate.build_dataset(seed, listed_fraction=fraction)[0] for seed in SEEDS for fraction in LISTED_FRACTIONS]


def pooled(policy, events_list):
    """Comptes cumulés sur tous les jeux : légitimes et occasions d'attaque."""
    total = {"credentialed": 0, "alerted": 0, "blocked": 0, "opportunities": 0, "succeeded": 0, "detected": 0}
    for events in events_list:
        summary = metrics.summarize(events, replay_c3(events, policy=policy))
        total["credentialed"] += summary["legit"]["credentialed"]
        total["alerted"] += summary["legit"]["alerted"]
        total["blocked"] += summary["legit"]["blocked"]
        total["opportunities"] += summary["attack"]["opportunities"]
        total["succeeded"] += summary["attack"]["succeeded"]
        total["detected"] += summary["attack"]["detected"]
    return total


def rates(total):
    return {
        "alert": total["alerted"] / total["credentialed"],
        "blocked": total["blocked"] / total["credentialed"],
        "attack_success": total["succeeded"] / total["opportunities"],
    }


def feasible(total):
    r = rates(total)
    return r["alert"] <= ALERT_MAX and r["blocked"] <= BLOCK_MAX


def ranking_key(total, weights):
    r = rates(total)
    distance = sum(abs(weights[name] - DEFAULT_WEIGHTS[name]) for name in SIGNAL_IDS)
    return (int(r["attack_success"] / BIN), r["alert"], distance)


class Search:
    def __init__(self, events_list, log_path):
        self.events_list = events_list
        self.log = open(log_path, "w", encoding="utf-8", newline="\n")
        self.trials = 0
        self.best = None  # (clé, poids, seuils, comptes, numéro d'essai)
        self.started = time.time()

    def trial(self, kind, weights, thresholds):
        policy = build_policy(weights, thresholds, version=f"trial-{self.trials}")
        total = pooled(policy, self.events_list)
        ok = feasible(total)
        key = ranking_key(total, weights) if ok else None
        improved = ok and (self.best is None or key < self.best[0])
        if improved:
            self.best = (key, dict(weights), dict(thresholds), total, self.trials)
        row = {"trial": self.trials, "kind": kind, "weights": weights, "thresholds": thresholds, "counts": total,
               "rates": rates(total), "feasible": ok, "key": key, "became_best": improved}
        self.log.write(json.dumps(row, sort_keys=True) + "\n")
        self.log.flush()
        self.trials += 1
        print(f"essai {row['trial']:3d} {kind:8s} admissible={ok!s:5s} attaques réussies={row['rates']['attack_success']:.3f} "
              f"légitimes sollicités={row['rates']['alert']:.3f} {'MEILLEUR' if improved else ''} "
              f"({time.time() - self.started:.0f} s)", flush=True)
        return improved


def run(out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    search = Search(datasets(), out_dir / "calibration-trials.jsonl")
    search.trial("default", DEFAULT_WEIGHTS, DEFAULT_THRESHOLDS)

    r = Rand(SEARCH_SEED)
    for _ in range(RANDOM_TRIALS):
        weights = {name: scaled(DEFAULT_WEIGHTS[name], r.pick(MULTIPLIERS)) for name in SIGNAL_IDS}
        thresholds = {name: r.pick(values) for name, values in THRESHOLD_GRID.items()}
        search.trial("random", weights, thresholds)

    if search.best is None:
        raise SystemExit("aucun essai admissible : voir calibration-trials.jsonl")
    _, weights, thresholds, _, _ = search.best
    weights, thresholds = dict(weights), dict(thresholds)
    for name in list(SIGNAL_IDS) + list(THRESHOLD_GRID):  # un passage de descente par coordonnées
        values = ([scaled(DEFAULT_WEIGHTS[name], m) for m in MULTIPLIERS] if name in SIGNAL_IDS else THRESHOLD_GRID[name])
        for value in dict.fromkeys(values):
            if value == (weights if name in SIGNAL_IDS else thresholds)[name]:
                continue
            candidate_w, candidate_t = dict(weights), dict(thresholds)
            (candidate_w if name in SIGNAL_IDS else candidate_t)[name] = value
            if search.trial("descent", candidate_w, candidate_t):
                weights, thresholds = candidate_w, candidate_t

    key, weights, thresholds, total, number = search.best
    search.log.close()
    summary = {
        "trials": search.trials, "best_trial": number, "ranking_key": list(key), "weights": weights,
        "thresholds": thresholds, "counts": total, "rates": rates(total),
        "default_is_best": number == 0, "seconds": round(time.time() - search.started),
    }
    (out_dir / "calibration-summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return summary


def write_policy(summary, path):
    data = json.loads(json.dumps(BASE))
    data["version"] = "2026-12-01-c1"
    data["description"] = (
        "Politique calibrée sur les graines 101 à 103 (voir docs/05-TESTS/Pré-enregistrement de la campagne.md), "
        f"essai {summary['best_trial']} sur {summary['trials']}. Les poids restent des hypothèses réglées sur des "
        "données synthétiques."
    )
    data["weights"], data["thresholds"] = summary["weights"], summary["thresholds"]
    parse_policy(data)  # refuse une politique invalide avant de l'écrire
    Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--write-policy", type=Path, required=True)
    args = parser.parse_args(argv)
    summary = run(args.out)
    write_policy(summary, args.write_policy)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
