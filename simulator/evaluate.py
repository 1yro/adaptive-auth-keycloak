"""Campagne d'évaluation pré-enregistrée (docs/05-TESTS/Pré-enregistrement de la campagne.md).

    python -m simulator.evaluate --out simulator/results/phase10

Graines d'évaluation uniquement, politique de départ et politique calibrée figées. Écrit
evaluation.json (tous les nombres) et evaluation.md (tableaux). Ne règle rien.
"""

import argparse
import hashlib
import json
import platform
import sys
from pathlib import Path

from . import generate, metrics, profiles
from .calibrate import BASE, DEFAULT_THRESHOLDS, DEFAULT_WEIGHTS, build_policy
from .replay import DEFAULT_POLICY, replay

ROOT = Path(__file__).resolve().parent.parent
EVALUATION_SEEDS = (201, 202, 203, 204, 205)
FRACTIONS = (0.3, 0.0)
CALIBRATED_POLICY = ROOT / "risk-engine" / "policy" / "calibrated-v1.json"
LEGACY_CONFIGS = ("C0", "C1", "C2")


def file_hash(*paths):
    data = b"".join(Path(p).read_bytes().replace(b"\r\n", b"\n") for p in sorted(map(str, paths)))
    return hashlib.sha256(data).hexdigest()


def fingerprints():
    simulator = ROOT / "simulator"
    return {
        "generator": generate.generator_fingerprint(),
        "replay_metrics_run_live": file_hash(*(simulator / n for n in ("replay.py", "metrics.py", "run.py", "live.py"))),
        "calibrate_evaluate": file_hash(simulator / "calibrate.py", simulator / "evaluate.py"),
        "engine_core": file_hash(*(ROOT / "risk-engine" / "risk_engine").glob("*.py")),
        "policy_default": file_hash(DEFAULT_POLICY),
        "policy_calibrated": file_hash(CALIBRATED_POLICY),
        "geo_reputation": file_hash(ROOT / "risk-engine" / "data" / "geo-lab.csv", ROOT / "risk-engine" / "data" / "reputation-lab.txt"),
    }


def load_policy_file(path):
    from risk_engine.policy import load_policy

    return load_policy(path)


def configurations(calibrated):
    return {
        "C0": lambda events: replay(events, "C0"),
        "C1": lambda events: replay(events, "C1"),
        "C2": lambda events: replay(events, "C2"),
        "C3 départ": lambda events: replay(events, "C3", policy=load_policy_file(DEFAULT_POLICY)),
        "C3 calibrée": lambda events: replay(events, "C3", policy=calibrated),
    }


def evaluate_population(profile, fraction, seeds, calibrated):
    """Résumés par graine et par configuration pour une population et une part d'adresses listées."""
    per_seed = {name: [] for name in configurations(calibrated)}
    datasets = {}
    for seed in seeds:
        events, manifest = generate.build_dataset(seed, listed_fraction=fraction, overrides=profiles.PROFILES[profile])
        datasets[seed] = manifest["events_sha256"]
        for name, run in configurations(calibrated).items():
            per_seed[name].append(metrics.summarize(events, run(events)))
    return per_seed, datasets


def spread(per_seed_summaries):
    def bounds(getter):
        values = [getter(s) for s in per_seed_summaries if getter(s) is not None]
        return [round(min(values), 4), round(max(values), 4)] if values else None

    return {
        "legit_alerted": bounds(lambda s: s["legit"]["false_positive_challenged"]["rate"]),
        "legit_blocked": bounds(lambda s: s["legit"]["false_positive_blocked"]["rate"]),
        "attack_succeeded": bounds(lambda s: s["attack"]["false_negative"]["rate"]),
    }


def sensitivity(calibrated_weights, calibrated_thresholds, seeds):
    """Un paramètre à la fois ; description de la fragilité, pas un nouveau réglage."""
    datasets = [generate.build_dataset(seed, listed_fraction=0.3)[0] for seed in seeds]

    def measure(weights, thresholds):
        policy = build_policy(weights, thresholds, version="sensibilité")
        summaries = [metrics.summarize(events, replay(events, "C3", policy=policy)) for events in datasets]
        pooled = metrics.pool(summaries)
        return {"legit_alerted": pooled["legit"]["false_positive_challenged"]["rate"],
                "legit_blocked": pooled["legit"]["false_positive_blocked"]["rate"],
                "attack_succeeded": pooled["attack"]["false_negative"]["rate"]}

    rows = [{"variant": "politique calibrée", **measure(calibrated_weights, calibrated_thresholds)}]
    for name, weight in calibrated_weights.items():
        for factor in (0.5, 1.5):
            changed = {**calibrated_weights, name: min(100, int(weight * factor + 0.5))}
            rows.append({"variant": f"poids {name} × {factor}", **measure(changed, calibrated_thresholds)})
    for name, value in calibrated_thresholds.items():
        for delta in (-10, 10):
            changed = {**calibrated_thresholds, name: value + delta}
            if not changed["moderate"] < changed["high"] < changed["critical"] or changed["moderate"] < 1:
                rows.append({"variant": f"seuil {name} {delta:+d}", "skipped": "ordre des seuils non respecté"})
                continue
            rows.append({"variant": f"seuil {name} {delta:+d}", **measure(calibrated_weights, changed)})
    return rows


def run(out_dir, seeds=EVALUATION_SEEDS, do_sensitivity=True):
    out_dir.mkdir(parents=True, exist_ok=True)
    calibrated = load_policy_file(CALIBRATED_POLICY)
    calibrated_data = json.loads(CALIBRATED_POLICY.read_text(encoding="utf-8"))
    report = {
        "seeds": list(seeds),
        "python": platform.python_version(), "machine": platform.platform(),
        "policies": {"depart": json.loads(DEFAULT_POLICY.read_text(encoding="utf-8")), "calibrated": calibrated_data},
        "fingerprints": fingerprints(), "populations": {},
    }
    for profile in ("reference", "nomades"):
        for fraction in FRACTIONS:
            per_seed, hashes = evaluate_population(profile, fraction, seeds, calibrated)
            key = f"{profile}|listed={fraction}"
            report["populations"][key] = {
                "dataset_sha256": hashes,
                "pooled": {name: metrics.pool(items) for name, items in per_seed.items()},
                "spread": {name: spread(items) for name, items in per_seed.items()},
            }
            print(f"{key} : terminé", flush=True)
    if do_sensitivity:
        report["sensitivity"] = sensitivity(calibrated_data["weights"], calibrated_data["thresholds"], seeds)
        print("sensibilité : terminée", flush=True)
    (out_dir / "evaluation.json").write_text(json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    (out_dir / "evaluation.md").write_text(markdown(report), encoding="utf-8", newline="\n")
    return report


def pct(item):
    return "n/a" if item["rate"] is None else (
        f"{item['rate'] * 100:.1f} % [{item['ci95'][0] * 100:.1f} ; {item['ci95'][1] * 100:.1f}] ({item['k']}/{item['n']})")


def markdown(report):
    lines = []
    for key, population in report["populations"].items():
        lines += [f"### {key}", "", "| Mesure | " + " | ".join(population["pooled"]) + " |",
                  "|---|" + "---|" * len(population["pooled"])]
        rows = [
            ("Légitimes sollicités ou bloqués", lambda s: pct(s["legit"]["false_positive_challenged"])),
            ("Légitimes bloqués", lambda s: pct(s["legit"]["false_positive_blocked"])),
            ("Sollicitations pour 100 connexions", lambda s: f"{s['legit']['prompts_per_100_logins']:.1f}"),
            ("Attaques réussies (FNR)", lambda s: pct(s["attack"]["false_negative"])),
            ("Attaques détectées", lambda s: pct(s["attack"]["detection"])),
            ("Campagnes compromises", lambda s: pct(s["attack"]["campaigns_compromised"])),
            ("Précision", lambda s: pct(s["precision"])),
        ]
        for label, getter in rows:
            lines.append(f"| {label} | " + " | ".join(getter(s) for s in population["pooled"].values()) + " |")
        lines += ["", "Par graine (minimum ; maximum) :", "", "| Configuration | Légitimes sollicités | Attaques réussies |", "|---|---|---|"]
        for name, bounds in population["spread"].items():
            fmt = lambda b: "n/a" if b is None else f"{b[0] * 100:.1f} % ; {b[1] * 100:.1f} %"
            lines.append(f"| {name} | {fmt(bounds['legit_alerted'])} | {fmt(bounds['attack_succeeded'])} |")
        scenarios = population["pooled"]["C3 calibrée"]["per_scenario"]
        lines += ["", "Par scénario, C3 calibrée (tentatives au mot de passe correct) :", "",
                  "| Scénario | Tentatives | Sollicitées ou bloquées | Bloquées | Réussies |", "|---|---|---|---|---|"]
        for name, row in scenarios.items():
            lines.append(f"| {name} | {row.get('n', 0)} | {row.get('alerted', 0)} | {row.get('blocked', 0)} | {row.get('succeeded', 0)} |")
        lines.append("")
    if "sensitivity" in report:
        lines += ["### Sensibilité (politique calibrée, population de référence, 30 % listées)", "",
                  "| Variante | Légitimes sollicités | Légitimes bloqués | Attaques réussies |", "|---|---|---|---|"]
        for row in report["sensitivity"]:
            if "skipped" in row:
                lines.append(f"| {row['variant']} | {row['skipped']} | | |")
            else:
                lines.append(f"| {row['variant']} | {row['legit_alerted'] * 100:.1f} % | {row['legit_blocked'] * 100:.2f} % | "
                             f"{row['attack_succeeded'] * 100:.1f} % |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seeds", type=int, nargs="+", default=list(EVALUATION_SEEDS),
                        help="graines (défaut : évaluation ; pour un essai technique, utiliser 0)")
    parser.add_argument("--no-sensitivity", action="store_true")
    args = parser.parse_args(argv)
    run(args.out, tuple(args.seeds), not args.no_sensitivity)
    return 0


if __name__ == "__main__":
    sys.exit(main())
