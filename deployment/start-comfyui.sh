#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
root="$(pwd)"
runtime="$root/.local/comfy-data"
model="$root/.local/image-models/sd_xl_base_1.0.safetensors"
if curl -fsS --max-time 3 http://127.0.0.1:8188/system_stats >/dev/null 2>&1; then
  echo "ComfyUI is already listening at http://127.0.0.1:8188"
  exit 0
fi
[ -x .local/comfy-venv/bin/python ] && [ -f .local/ComfyUI/main.py ] || {
  echo "Install ComfyUI and its virtual environment as described in docs/models.md."
  exit 1
}
[ -f "$model" ] || { echo "The SDXL checkpoint is missing from .local/image-models."; exit 1; }
mkdir -p "$runtime/models/checkpoints"
if [ ! -e "$runtime/models/checkpoints/sd_xl_base_1.0.safetensors" ]; then
  ln -s "$model" "$runtime/models/checkpoints/sd_xl_base_1.0.safetensors"
fi
.venv/bin/python deployment/detach.py comfyui env PYTORCH_ENABLE_MPS_FALLBACK=1   "$root/.local/comfy-venv/bin/python" "$root/.local/ComfyUI/main.py"   --listen 127.0.0.1 --port 8188 --base-directory "$runtime"   --disable-auto-launch --disable-all-custom-nodes --offline
for check in {1..120}; do
  if curl -fsS --max-time 2 http://127.0.0.1:8188/system_stats >/dev/null 2>&1; then
    echo "ComfyUI is running at http://127.0.0.1:8188"
    exit 0
  fi
  if ! kill -0 "$(cat .local/comfyui.pid)" 2>/dev/null; then break; fi
  sleep .5
done
echo "ComfyUI did not start. See .local/comfyui.log."
exit 1
