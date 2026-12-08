# Local AI models

Run `bash ./setup.sh --with-images` from the app directory to install both inference services and start the app. See [handover](../HANDOVER.md) for the prerequisites.

## Text with Ollama

The default is `qwen3:4b-instruct-2507-q4_K_M`. The Apache 2.0 model is about 2.50 GB. Ollama downloads it to its own model store. To install it on a running Ollama service manually:

```sh
ollama pull qwen3:4b-instruct-2507-q4_K_M
```

Set the model and endpoint in `.env` or in **AI settings**. TwoByte Ads validates structured results, retries malformed output, and serializes generation so text and image models compete less for memory.

[Ollama model](https://ollama.com/library/qwen3:4b-instruct-2507-q4_K_M) · [Qwen model card](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507)

## Artwork with ComfyUI

TwoByte Ads uses Stable Diffusion XL 1.0 as the default image engine. The checkpoint is 6.94 GB and is distributed under CreativeML Open RAIL++-M. The installer checks the official SHA-256 hash and installs the tested ComfyUI revision and its Python dependencies under `.local/`. To install this part after a text-only setup:

```sh
bash ./deployment/install-comfyui.sh
bash ./deployment/start-comfyui.sh
```

The local service listens on `127.0.0.1:8188`. For another ComfyUI installation, configure a reachable endpoint and the checkpoint filename in **AI settings**. Use **Check saved connection** before generating.

Upload an optional subject photo or illustration in **Business profile → Reference image**. ComfyUI can use it as an image-to-image reference. The reference strength controls how closely the model follows the uploaded composition. Use **Design direction** in the draft editor to change the layout, save, and click **Regenerate image**.

SDXL draws the subject artwork. TwoByte Ads adds the headline, logo, supporting copy, CTA and any supplied contact information in Chrome or Playwright Chromium. A first SDXL job on an Apple Silicon machine may take a few minutes.

[ComfyUI manual installation](https://docs.comfy.org/installation/manual_install) · [Official SDXL checkpoint](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0/blob/main/sd_xl_base_1.0.safetensors)
