#!/usr/bin/env bash
set -euo pipefail

cd "${1:-.}"
if [[ ! -f compose.yaml || ! -f .env.example || ! -f pipeline/render.py ]]; then
  echo "Run from the Frame Studio checkout, or pass its path as an argument." >&2
  exit 1
fi

if [[ $(uname -s) == Darwin && -x /Applications/Docker.app/Contents/Resources/bin/docker ]]; then
  export PATH="$PATH:/Applications/Docker.app/Contents/Resources/bin"
fi
if ! command -v docker >/dev/null || ! docker compose version >/dev/null 2>&1; then
  echo "Install Docker with Compose v2, then run setup again." >&2
  exit 1
fi
if ! docker info >/dev/null 2>&1; then
  if [[ $(uname -s) == Darwin && -d /Applications/Docker.app ]]; then
    open -a Docker
    for ((i=0; i<60; i++)); do
      docker info >/dev/null 2>&1 && break
      sleep 2
    done
  fi
  docker info >/dev/null || { echo "Start the Docker engine for your current context and rerun setup." >&2; exit 1; }
fi

if [[ ! -e .env ]]; then
  (umask 077; set -C; cat .env.example > .env)
fi
docker compose config --quiet
if [[ -z $(docker compose ps --status running -q frame-studio) ]]; then
  docker compose up --build -d frame-studio
fi

url=http://127.0.0.1:8765
for ((i=0; i<30; i++)); do
  if curl -fsS --max-time 3 "$url/api/jobs" 2>/dev/null | docker compose exec -T frame-studio python -c '
import json, os, sys
try:
    worker = json.load(sys.stdin)["worker"]
except (ValueError, KeyError):
    sys.exit(1)
if not worker["running"]:
    sys.exit(1)
print("Worker:", "busy" if worker["busy"] else "ready")
print("Gemini key:", "configured" if os.getenv("GEMINI_API_KEY", "").strip() else "optional, currently unset")
'; then
    echo "Frame Studio is available at $url"
    exit 0
  fi
  sleep 1
done
echo "Frame Studio did not become ready. Inspect docker compose logs --tail=40 frame-studio." >&2
exit 1
