#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077

python=.venv/bin/python
comfy=.local/ComfyUI
comfy_python=.local/comfy-venv/bin/python
revision=5732bd4cd573ea2760cd7d1965acf80909e0945d
model=.local/image-models/sd_xl_base_1.0.safetensors
model_url=https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0/resolve/main/sd_xl_base_1.0.safetensors
model_sha=31e35c80fc4829d14f90153f4c74cd59c90b779f6afe05a74cd6120b893f7e5b

[ -x "$python" ] || { echo "Run ./setup.sh first to install Python dependencies."; exit 1; }
command -v git >/dev/null || { echo "Install Git before installing ComfyUI."; exit 1; }
mkdir -p "$comfy" .local/image-models
if [ ! -d "$comfy/.git" ]; then
  git -C "$comfy" init -q
fi
if [ ! -f "$comfy/main.py" ]; then
  git -C "$comfy" fetch --depth 1 https://github.com/Comfy-Org/ComfyUI.git "$revision"
  git -C "$comfy" checkout --detach FETCH_HEAD
fi
if [ ! -x "$comfy_python" ]; then
  "$python" -m venv .local/comfy-venv
fi
if [ ! -f .local/comfy-venv/requirements-installed ] ||
   ! cmp -s "$comfy/requirements.txt" .local/comfy-venv/requirements-installed; then
  "$comfy_python" -m pip install -r "$comfy/requirements.txt"
  cp "$comfy/requirements.txt" .local/comfy-venv/requirements-installed
fi
if [ ! -f "$model" ]; then
  echo "Downloading the SDXL checkpoint (6.94 GB)."
  curl --fail --location --retry 2 --continue-at - --output "$model.part" "$model_url"
  "$python" -c 'import hashlib,sys; f=open(sys.argv[1],"rb"); result=hashlib.file_digest(f,"sha256").hexdigest(); sys.exit(0 if result == sys.argv[2] else "SDXL checksum mismatch. Remove the incomplete .part file and retry.")'     "$model.part" "$model_sha"
  mv "$model.part" "$model"
fi
echo "ComfyUI and SDXL are installed under .local/."
