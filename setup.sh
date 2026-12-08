#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077

db_mode=auto
with_images=false
without_ai=false
while [ "$#" -gt 0 ]; do
  case "$1" in
    --db) db_mode="${2:?Supply auto, native, docker, or external after --db}"; shift ;;
    --with-images) with_images=true ;;
    --without-ai) without_ai=true ;;
    -h|--help)
      echo "Usage: ./setup.sh [--db auto|native|docker|external] [--with-images | --without-ai]"
      exit 0 ;;
    *) echo "Unknown setup option: $1"; exit 1 ;;
  esac
  shift
done
if "$with_images" && "$without_ai"; then
  echo "Choose either --with-images or --without-ai."
  exit 1
fi
if ! command -v node >/dev/null || ! command -v npm >/dev/null ||
   ! node -e 'process.exit(Number(process.versions.node.split(".")[0])>=22?0:1)'; then
  echo "Install Node.js 22 or newer, including npm."
  exit 1
fi
if [ ! -x .venv/bin/python ]; then
  python="${PYTHON_BIN:-$(command -v python3.11 || command -v python3 || true)}"
  if [ -z "$python" ] || ! "$python" -c 'import sys; sys.exit(sys.version_info < (3,11))'; then
    echo "Install Python 3.11 or newer, or set PYTHON_BIN to its executable."
    exit 1
  fi
  "$python" -m venv .venv
fi
mkdir -p .local
chmod 700 .local
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python deployment/setup_database.py "$db_mode"
npm --cache "$PWD/.local/npm-cache" --prefix frontend ci --no-audit --no-fund

dotenv_value() {
  .venv/bin/python -c 'import os,sys; from dotenv import load_dotenv; load_dotenv(); print(os.getenv(sys.argv[1],sys.argv[2]))' "$1" "$2"
}
if ! "$without_ai"; then
  ollama_url="$(dotenv_value OLLAMA_BASE_URL http://127.0.0.1:11434)"
  model="$(dotenv_value OLLAMA_MODEL qwen3:4b-instruct-2507-q4_K_M)"
  local_ollama=false
  case "$ollama_url" in http://127.0.0.1:11434|http://localhost:11434) local_ollama=true;; esac
  if ! curl -fsS --max-time 4 "$ollama_url/api/tags" >/dev/null 2>&1 && "$local_ollama"; then
    command -v ollama >/dev/null || { echo "Install Ollama and make its CLI available on PATH."; exit 1; }
    .venv/bin/python deployment/detach.py ollama env OLLAMA_HOST=127.0.0.1:11434       OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_NUM_PARALLEL=1 OLLAMA_KEEP_ALIVE=0 OLLAMA_NO_CLOUD=1 ollama serve
    for attempt in {1..35}; do
      if curl -fsS --max-time 3 "$ollama_url/api/tags" >/dev/null 2>&1; then break; fi
      sleep 0.4
    done
  fi
  if ! curl -fsS --max-time 5 "$ollama_url/api/tags" > .local/ollama-models.json; then
    echo "Ollama is unavailable at $ollama_url. For local Ollama inspect .local/ollama.log."
    exit 1
  fi
  if ! .venv/bin/python -c 'import json,sys; models=json.load(open(".local/ollama-models.json"))["models"]; sys.exit(sys.argv[1] not in {item["name"] for item in models})' "$model"; then
    if ! "$local_ollama"; then
      echo "Install $model on the configured Ollama server and rerun setup."
      exit 1
    fi
    command -v ollama >/dev/null || { echo "Install the Ollama CLI and download $model."; exit 1; }
    OLLAMA_HOST="$ollama_url" ollama pull "$model"
  fi
fi

if "$with_images"; then
  if ! (cd frontend && node --input-type=module -e '
    import {chromium} from "playwright";
    let browser;
    try { browser=await chromium.launch({channel:"chrome"}); }
    catch { browser=await chromium.launch(); }
    await browser.close();
  ' >/dev/null 2>&1); then
    (cd frontend && ./node_modules/.bin/playwright install chromium)
  fi
  ./deployment/install-comfyui.sh
  ./deployment/start-comfyui.sh
fi
./start.sh
