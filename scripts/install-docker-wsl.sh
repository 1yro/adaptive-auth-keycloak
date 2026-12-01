#!/usr/bin/env bash
# Installe Docker Engine dans Ubuntu (WSL), d'après la procédure officielle :
# https://docs.docker.com/engine/install/ubuntu/ (relevée le 2026-12-01).
# À relire puis à lancer soi-même : bash scripts/install-docker-wsl.sh
# N'ajoute personne au groupe « docker » et ne désinstalle rien.
set -euo pipefail

. /etc/os-release
if [ "$ID" != "ubuntu" ]; then
  echo "Ce script vise Ubuntu (système détecté : $ID)." >&2
  exit 1
fi

# Paquets signalés comme incompatibles par Docker : on s'arrête sans les retirer.
conflicts=$(dpkg-query -W -f='${db:Status-Abbrev} ${Package}\n' \
  docker.io docker-compose docker-compose-v2 docker-doc docker-buildx \
  podman-docker containerd runc 2>/dev/null | awk '$1 == "ii" { print $2 }' || true)
if [ -n "$conflicts" ]; then
  echo "Paquets incompatibles installés, à examiner avant de continuer :" >&2
  echo "$conflicts" >&2
  exit 1
fi

# Clé GPG officielle de Docker
sudo apt update
sudo apt install ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc

# Dépôt apt officiel
sudo tee /etc/apt/sources.list.d/docker.sources <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: $(. /etc/os-release && echo "${UBUNTU_CODENAME:-$VERSION_CODENAME}")
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF

sudo apt update
sudo apt install docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

# Vérification
sudo docker run --rm hello-world
sudo docker compose version
