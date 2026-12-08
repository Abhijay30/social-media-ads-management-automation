# TwoByte Ads handover

This is a source-only handover for the local TwoByte Ads app. It includes the frontend branding, backend, database migrations, and installers. Each installation creates its own database, secrets, users and media store.

## Paste this into your AI coding assistant

> Set up TwoByte Ads from the current extracted project folder. Read HANDOVER.md first. Check the operating system and install the required tools from their official sources where missing. On macOS or Linux, run `bash ./setup.sh --with-images` after the prerequisites are installed. On Windows, use a WSL2 shell for the app and verify that Ollama and ComfyUI are reachable from that shell. Keep all app services bound to localhost for the first run. Let setup create new local secrets. Start and verify the app with `bash ./health-check.sh`, then open http://127.0.0.1:4173 and confirm I can register a new account. Ask only for permissions required by this machine and for any optional social-platform credentials. Verify draft generation with a test profile. Keep generated posts in the approval queue.

## Install first

- **Git and curl** for fetching dependencies and the image checkpoint.
- **Python 3.11** recommended for the app and ComfyUI. Use the installed interpreter via `PYTHON_BIN` if it is absent from your PATH.
- **Node.js 22 or newer**, including npm.
- **PostgreSQL 16 server binaries** or **Docker with Compose**. Setup uses installed PostgreSQL 16 binaries when available. Otherwise it starts only PostgreSQL with Compose. An existing external PostgreSQL server is also supported.
- **Ollama** with its command-line tool available in the shell.
- **Google Chrome or Playwright Chromium**. The setup uses available Chrome or installs Chromium for rendering poster text. On Linux, follow Playwright's OS dependency instructions if the browser reports missing libraries.
- **About 20 GB of free disk space** for a full installation. The two model weights alone total about 9.44 GB. The earlier local generation test used an Apple Silicon Mac with 16 GB RAM. CPU-only artwork generation can be slow.

[Python](https://www.python.org/downloads/) · [Node.js](https://nodejs.org/en/download) · [PostgreSQL](https://www.postgresql.org/download/) · [Docker](https://docs.docker.com/get-started/get-docker/) · [Ollama](https://ollama.com/download) · [ComfyUI hardware setup](https://docs.comfy.org/installation/manual_install) · [Playwright browsers](https://playwright.dev/docs/browsers)

## Set up and run

Open a shell at the root of the extracted app folder, next to `setup.sh`.

```sh
bash ./setup.sh --with-images
bash ./health-check.sh
```

This creates `.env` with private, unique keys, creates a PostgreSQL database, installs Python and npm dependencies, starts or connects to Ollama, downloads the configured text model, installs ComfyUI and the SDXL checkpoint, runs migrations, and starts the app. Re-run the same setup command after a reboot if the local database or AI services are stopped. Existing `.env` values and application data remain in use.

If PostgreSQL 16 is installed but setup cannot find its tools, set `POSTGRES_BIN` to the directory containing `pg_ctl` and `initdb`. If using Docker, start Docker before running setup and add `--db docker`. To use your own PostgreSQL, copy `.env.example` to `.env`, set `DATABASE_URL`, `APP_SECRET_KEY`, and `TOKEN_ENCRYPTION_KEY`, then run setup with `--db external`. Generate fresh server-side keys as described in the [manual setup](README.md#manual-configuration).

For a text-only first run, use `bash ./setup.sh`. For UI and database verification without model downloads, use `bash ./setup.sh --without-ai`. For an already installed remote ComfyUI service, set `COMFYUI_BASE_URL` and `COMFYUI_MODEL` in `.env`, then configure and test the connection from **AI settings**. The `--with-images` flag is for installing the local service.

## Model downloads

- **Caption and planning.** Ollama `qwen3:4b-instruct-2507-q4_K_M`, about 2.50 GB, at `http://127.0.0.1:11434`.
- **Poster artwork.** ComfyUI with `sd_xl_base_1.0.safetensors`, about 6.94 GB, at `http://127.0.0.1:8188`.
- **App and database.** TwoByte Ads at `http://127.0.0.1:4173` and PostgreSQL 16 at `127.0.0.1:55432`.

Ollama uses its own model store. ComfyUI, the SDXL checkpoint, and generated files stay under the app's ignored `.local/` runtime directory. The SDXL installer verifies the download against the official SHA-256 checksum.

[Qwen model](https://ollama.com/library/qwen3:4b-instruct-2507-q4_K_M) · [Official SDXL checkpoint](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0/blob/main/sd_xl_base_1.0.safetensors)

## Verify the first draft

1. Open [TwoByte Ads](http://127.0.0.1:4173), register and create a new business profile.
2. Choose **Only when requested** during onboarding to test a single draft. In **AI settings**, choose **Check saved connection** and verify both engines if you installed images.
3. Choose **Generate content** on the overview, request **one draft**, and open **Approval queue** when it finishes. A first poster can take a few minutes while the model loads. Image generation can be verified with the app pointed at an existing compatible ComfyUI endpoint.
4. Connect social accounts only when ready. Live publishing and metrics require your own app credentials, permissions, and eligible destinations. For Instagram, also configure reachable HTTPS media delivery. [Social API setup](docs/social-setup.md)

Run `bash ./stop.sh` to stop the app and workers. PostgreSQL, Ollama and ComfyUI run separately. Keep `.env` private and preserve a local backup if it contains accounts or content.
