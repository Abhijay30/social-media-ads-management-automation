# TwoByte Ads

Local-first social marketing automation. TwoByte Ads plans and writes social posts, produces branded creatives, and queues drafts for review. Publication requires explicit approval of a specific revision, destination, and time.

## Quick start

Read [HANDOVER.md](HANDOVER.md) for required tools, model sizes, and instructions you can give to a coding assistant. After installing the prerequisites, run:

```sh
bash ./setup.sh --with-images
bash ./health-check.sh
```

Open [TwoByte Ads](http://127.0.0.1:4173), register, and create a business. The setup creates private configuration, installs dependencies and models on this machine, starts the database and AI services, and applies migrations. Use `bash ./setup.sh --without-ai` to start the app and test its workflow without downloading models.

Normal app commands are `bash ./start.sh`, `bash ./health-check.sh`, and `bash ./stop.sh`. The app shutdown command stops only its API and background workers. Re-run setup to restart a locally installed database or AI service after reboot. Logs are under `.local/`.

## Manual configuration

Use Python 3.11, Node.js 22+, and a PostgreSQL 16 database. For an existing database:

```sh
cp .env.example .env
chmod 600 .env
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm --prefix frontend ci
openssl rand -hex 32
.venv/bin/python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'
```

Set `DATABASE_URL` to the PostgreSQL connection string. Use the first generated value for `APP_SECRET_KEY` and the second for `TOKEN_ENCRYPTION_KEY`. Set `APP_ORIGIN` to the browser origin when changing the port or host. [Model setup](docs/models.md) and [Social API setup](docs/social-setup.md) explain the optional service configuration and credential requirements.

## Workflow

Choose a business cadence or request a content plan on demand. Review proposed dates in **Content calendar** and inspect captions and creatives in **Approval queue**. Editing a reviewed revision invalidates its approval. Select a connected destination and a future time to publish an approved draft. Ambiguous provider responses are held for review.

## Source and verification

- `frontend/` contains the React and TypeScript interface, local branding assets, and the Chromium-based poster renderer.
- `backend/` contains FastAPI routes, tenant boundaries, transactional PostgreSQL migrations, AI adapters, and background workers.
- `deployment/` contains setup helpers for the database and local image service.

```sh
.venv/bin/python -m unittest discover -s backend/tests -v
npm --prefix frontend run build
POSTROOM_BROWSER_CHANNEL=chrome npm --prefix frontend run test
```

The backend suite uses a temporary PostgreSQL schema. The browser suite requires a running app and creates test accounts. Run tests in an isolated local installation. The automated suites use mocked provider requests and do not publish to a real social account.
