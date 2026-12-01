#!/usr/bin/env bash
# Rejoue un jeu du simulateur par l'API réelle du moteur (voir simulator/live.py) et compare les
# décisions au rejeu hors ligne. À lancer à la racine, pile démarrée, sous Linux ou WSL :
#   bash scripts/live_replay.sh DOSSIER_DU_JEU [SORTIE] [POLITIQUE_DANS_LE_CONTENEUR]
# Avec une politique (ex. /app/policy/calibrated-v1.json), un second moteur est lancé sur le port 8001 avec
# cette politique, utilisé pour le rejeu, puis arrêté ; le moteur principal reste inchangé.
# DOSSIER_DU_JEU contient events.jsonl et outcomes-C3.jsonl (produits par `python -m simulator.run`).
set -euo pipefail
cd "$(dirname "$0")/.."
dataset=${1:?dossier du jeu}
output=${2:-$dataset/outcomes-live.jsonl}
policy=${3:-}
port=8000

tar -cf - --exclude=__pycache__ --exclude=tests --exclude=out simulator |
  docker compose exec -T risk-engine sh -c 'rm -rf /tmp/sim && mkdir -p /tmp/sim && tar -xf - -C /tmp/sim'
docker compose exec -T risk-engine sh -c 'cat > /tmp/sim/events.jsonl' < "$dataset/events.jsonl"
if [ -n "$policy" ]; then
  port=8001
  docker compose exec -T -d -e RISK_POLICY_PATH="$policy" risk-engine \
    uvicorn risk_engine.main:app --host 127.0.0.1 --port "$port" --no-server-header
  for _ in $(seq 1 30); do
    docker compose exec -T risk-engine python -c \
      "import urllib.request; urllib.request.urlopen('http://127.0.0.1:$port/health', timeout=2)" </dev/null 2>/dev/null && break
    sleep 1
  done
fi
docker compose exec -T -e RISK_ENGINE_PORT="$port" risk-engine sh -c \
  'cd /tmp/sim && PYTHONPATH=/app python -m simulator.live events.jsonl outcomes-live.jsonl' \
  </dev/null | tee "$dataset/live-stats.json"
if [ -n "$policy" ]; then  # arrête le second moteur (l'image n'a pas pkill)
  docker compose exec -T risk-engine python -c \
    "import os,signal; [os.kill(int(p),signal.SIGTERM) for p in os.listdir('/proc') if p.isdigit() and b'--port\x008001' in open('/proc/'+p+'/cmdline','rb').read()]" </dev/null
fi
docker compose exec -T risk-engine cat /tmp/sim/outcomes-live.jsonl </dev/null > "$output"

python3 - "$dataset/outcomes-C3.jsonl" "$output" <<'PY'
import json, sys
fields = ("id", "password_ok", "evaluated", "level", "score", "fired", "challenged", "blocked", "success", "reason")
load = lambda path: [json.loads(line) for line in open(path, encoding="ascii")]
offline, live = load(sys.argv[1]), load(sys.argv[2])
assert len(offline) == len(live), (len(offline), len(live))
different = [(a["id"], {k: (a[k], b[k]) for k in fields if a[k] != b[k]}) for a, b in zip(offline, live)
             if any(a[k] != b[k] for k in fields)]
print(f"{len(live)} tentatives comparées : {len(different)} différence(s) entre le rejeu hors ligne et l'API réelle")
for item in different[:5]:
    print("  ", item)
sys.exit(1 if different else 0)
PY
