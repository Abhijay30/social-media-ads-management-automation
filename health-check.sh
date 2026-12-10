#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
dotenv_value() {
  .venv/bin/python -c 'import os,sys; from dotenv import load_dotenv; load_dotenv(); print(os.getenv(sys.argv[1],sys.argv[2]))' "$1" "$2"
}
port="$(dotenv_value APP_PORT 4173)"
ollama="$(dotenv_value OLLAMA_BASE_URL http://127.0.0.1:11434)"
model="$(dotenv_value OLLAMA_MODEL qwen3:4b-instruct-2507-q4_K_M)"
curl -fsS --max-time 5 "http://127.0.0.1:$port/api/health"
echo
failed=0
for worker in scheduler generation publication growth; do
  file=".local/$worker.pid"
  if [ -s "$file" ] && kill -0 "$(cat "$file")" 2>/dev/null &&
     ps -p "$(cat "$file")" -o command= | grep -F "backend.workers $worker" >/dev/null; then echo "$worker: running"
  else echo "$worker: unavailable"; failed=1; fi
done
if curl -fsS --max-time 5 "$ollama/api/tags" 2>/dev/null |
   .venv/bin/python -c 'import json,sys; exit(0 if sys.argv[1] in {x["name"] for x in json.load(sys.stdin)["models"]} else 1)' "$model" 2>/dev/null; then
  echo "Ollama: $model ready"
else
  echo "Ollama: default model unavailable. Configure or start Ollama before generating."
fi
comfy="$(dotenv_value COMFYUI_BASE_URL http://127.0.0.1:8188)"
checkpoint="$(dotenv_value COMFYUI_MODEL sd_xl_base_1.0.safetensors)"
if curl -fsS --max-time 5 "$comfy/object_info/CheckpointLoaderSimple" 2>/dev/null |
   .venv/bin/python -c 'import json,sys; choices=json.load(sys.stdin)["CheckpointLoaderSimple"]["input"]["required"]["ckpt_name"][0]; exit(0 if sys.argv[1] in choices else 1)' "$checkpoint" 2>/dev/null; then
  echo "ComfyUI: $checkpoint ready"
else
  echo "ComfyUI: artwork service or checkpoint unavailable."
fi
exit "$failed"
