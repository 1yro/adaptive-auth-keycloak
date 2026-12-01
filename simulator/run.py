"""Génère un jeu, le rejoue selon C0 à C3 et écrit les fichiers dans un dossier.

    python3 -m simulator.run --seed 0 --out simulator/out/dev0
    python3 -m simulator.run --seed 0 --users 40 --warmup-days 14 --test-days 7 --out simulator/out/pilote

Sortie : events.jsonl, outcomes-C0..C3.jsonl, manifest.json (paramètres, empreintes, politique).
Les mesures se lisent avec `--report`. Ne jamais régler la politique sur les graines d'évaluation
(simulator/seeds.json).
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

from . import generate, metrics, profiles, spec
from .replay import CONFIGS, DEFAULT_POLICY, replay, write_outcomes


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--users", type=int, default=200)
    parser.add_argument("--warmup-days", type=int, default=30)
    parser.add_argument("--test-days", type=int, default=14)
    parser.add_argument("--listed-fraction", type=float, default=0.3,
                        help="part des adresses d'attaque présentes dans la liste de réputation (défaut 0,3)")
    parser.add_argument("--profile", choices=sorted(profiles.PROFILES), default="reference",
                        help="variante de population (voir simulator/profiles.py)")
    parser.add_argument("--policy", type=Path, default=DEFAULT_POLICY)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--report", action="store_true", help="affiche les mesures de la phase de test")
    args = parser.parse_args(argv)

    events, manifest = generate.build_dataset(
        args.seed, args.users, args.warmup_days, args.test_days, args.listed_fraction,
        overrides=profiles.PROFILES[args.profile])
    args.out.mkdir(parents=True, exist_ok=True)
    generate.write_events(args.out / "events.jsonl", events)

    summaries = {}
    for config in CONFIGS:
        outcomes = replay(events, config, args.policy)
        write_outcomes(args.out / f"outcomes-{config}.jsonl", outcomes)
        summaries[config] = metrics.summarize(events, outcomes)
    manifest["policy_sha256"] = hashlib.sha256(args.policy.read_bytes()).hexdigest()
    manifest["configs"] = list(CONFIGS)
    (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    print(f"{spec.VERSION} graine {args.seed} : {manifest['events']} événements, empreinte {manifest['events_sha256'][:16]}")
    if args.report:
        print(metrics.format_table(summaries))
    return 0


if __name__ == "__main__":
    sys.exit(main())
