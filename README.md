<div align="center">

# WWE OS

**Business operations platform for Water Works Engineering: HR and payroll, purchasing, invoicing, documents, contracts and delivery challans on one Django kernel, with a Gemini-backed assistant and face-recognition attendance.**

[![CI](https://github.com/rithvin-us/wwe-OS/actions/workflows/ci.yml/badge.svg)](https://github.com/rithvin-us/wwe-OS/actions/workflows/ci.yml)
[![CodeQL](https://github.com/rithvin-us/wwe-OS/actions/workflows/codeql.yml/badge.svg)](https://github.com/rithvin-us/wwe-OS/actions/workflows/codeql.yml)
![Next.js](https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs&logoColor=white)
![Django](https://img.shields.io/badge/Django-6-092E20?logo=django&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)

[Modules](#modules) · [Production topology](#production-topology) · [Configuration](#configuration) · [Operations](#operations) · [Security](#security) · [Local development](#local-development) · [Docs](#documentation)

</div>

## Modules

The company is run by one operator who covers HR, IT and accounts, so the app has one account (email and password, or face login for the Owner) and no role gates in the UI. The RBAC and multi-tenant backend exists but stays dormant until a second user joins.

| Area | Status | Scope |
| --- | --- | --- |
| HR | Built | Employees, attendance, payroll, statutory registers, leave, onboarding, expenses, face check-in |
| Purchases | Built | Bill photos and PDFs sent to the Telegram bot, OCR'd through the AI gateway and posted to the API |
| Invoices | Built | Invoice generation, correction and status tracking, customers; double-entry ledger models (postings in progress) |
| Delivery Challans | Built | Word templates rendered to PDF with a SHA-256 verification hash |
| Documents | Built | Document vault on `platform/storage` (local or S3/R2) with full-text search |
| Contracts | Built | Contract records and expiry scanning |
| Automation | Backend only | Scheduled collection of tagged records; the web and mobile tab was removed, saved rules still run from `automation_run_due` |
| Workspace | Built | Briefing, assistant, approvals and deadlines across all modules |
| Inventory, maintenance, vendors, visitors, chatbot, reports | Not built | Blueprints only, in [`docs/modules/`](docs/modules/) |

**Rithu AI** answers questions about company data from the chat widget and `/assistant`. All model calls go through the `platform/ai` gateway, which defaults to Google Gemini.
**Face-AI** (`services/face-ai`) is a FastAPI service that matches faces with ArcFace and MTCNN, with anti-spoofing and liveness checks, for attendance and Owner login.

## Production topology

```mermaid
flowchart LR
    U[Browser / Android app] --> WEB[Vercel: Next.js web]
    WEB --> API[Render: wwe-os-backend<br/>Django + Gunicorn]
    API --> FACE[Face-AI via Cloudflare Tunnel]
    TG[Telegram] --> BOT[Render worker: wwe-os-telegram-bot]
    BOT --> API
    SCH[Render worker: wwe-os-scheduler<br/>pipeline_tick --loop] --> DB
    API --> DB[(PostgreSQL)]
    API --> GEM[Google Gemini]
    BOT --> GEM
    SCH --> GEM
```

| Component | Host | Defined in |
| --- | --- | --- |
| Web app (`apps/web`) | Vercel | `infrastructure/vercel/` |
| API (`platform/`) | Render web service, Singapore, `gunicorn config.wsgi --workers 1 --threads 4` (one worker until Redis is set) | `render.yaml` |
| Telegram ingestion bot (`services/telegram-bot`) | Render worker | `render.yaml` |
| Workflow scheduler (`manage.py pipeline_tick --loop`) | Render worker, same database as the API | `render.yaml` |
| Database | Managed PostgreSQL through `DATABASE_URL` (Supabase transaction pooler in the current setup) | — |
| Face-AI (`services/face-ai`) | On-site machine, exposed to the API through Cloudflare Tunnel; the tunnel must run as a service, since the API has no fallback when it is down | `docs/deployment/cloudflare-tunnel-setup.md` |
| Android app | Capacitor wrapper of the web app, built in CI | `.github/workflows/android-build.yml` |

The API is stateless (JWT per request), so it scales horizontally. PostgreSQL holds all state; Redis is used for cache, throttling and lockout when `REDIS_URL` is set, and falls back to in-process memory otherwise, which is only safe with a single process.

## Configuration

Every service reads its configuration from the environment. [`.env.example`](.env.example) lists every variable with comments. These must be set before a production deploy:

| Variable | Service | Notes |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | API, scheduler | Long random value |
| `DJANGO_DEBUG` | API, scheduler | `0`. Turns on HTTPS redirect, HSTS and secure cookies |
| `DJANGO_ALLOWED_HOSTS` | API | Include the Render host and any custom domain |
| `DATABASE_URL` | API, scheduler | Same database for both |
| `CORS_ALLOWED_ORIGINS` | API | The Vercel URL |
| `GEMINI_API_KEY` | API, bot, scheduler | Without it, OCR and PO parsing fall back to a low-confidence stub |
| `INGESTION_SERVICE_TOKENS` | API | `telegram-bot:<secret>`. Entries without a `name:` prefix are ignored |
| `PLATFORM_SERVICE_TOKEN` | Bot | The `<secret>` half of the entry above |
| `PLATFORM_API_URL` | Bot | Full `https://` URL of the API, not a bare host |
| `TELEGRAM_BOT_TOKEN` | Bot | From BotFather |
| `REGISTRATION_ENABLED` | API | `1` only while creating the first account, then back to `0` |
| `REDIS_URL` | API | Required for more than one Gunicorn worker to share lockout state |
| `METRICS_TOKEN` | API | Enables `/metrics`; scraper sends `Authorization: Bearer <token>` |

## Operations

**Deploys.** The Render build only installs dependencies. Migrations are deliberately left out of it, so an unreachable database cannot fail a good build (the cause of the 2026-11-02 outage). Run them as a separate step from a machine that can reach the database:

```bash
cd platform && DATABASE_URL='<pooler-url>' python manage.py migrate
```

On a paid Render plan, move this into `preDeployCommand`.

**Health checks.**

| Endpoint | Meaning |
| --- | --- |
| `GET /healthz` | Liveness. Use as the Render health check path |
| `GET /readyz` | Database and cache reachable. Check this first when the API answers but requests fail |
| `GET /metrics` | Prometheus metrics. Returns 404 until `METRICS_TOKEN` is set |

Requests slower than `SLOW_REQUEST_MS` (default 1000) are logged at WARNING.

**Backups.** Rely on the database provider's snapshots plus an independent `pg_dump` copy stored off the host. The procedure and quarterly restore drill are in [`database/backups/README.md`](database/backups/README.md). The `backup.sh` and `restore.sh` scripts it refers to are git-ignored and must be supplied on the machine that runs them.

**Scheduled jobs.** Only `pipeline_tick` runs continuously (the scheduler worker). `automation_run_due`, `alerts_check_due`, `contracts_expiry_scan` and `backup_record` are management commands with no schedule in `render.yaml`; run them from cron or a Render cron job.

## Security

- Before any deploy, `python manage.py check --deploy` must report no issues.
- [`SECURITY.md`](SECURITY.md) lists credentials that were once committed in `docker-compose.yml`. Rotate them before relying on a deployment.
- Auth lockout uses exponential backoff, capped at `AUTH_LOCKOUT_MAX_BACKOFF_SECONDS` (default 24 hours), so an account is never locked permanently.
- Gitleaks, CodeQL and dependency audits run in CI.

## Local development

Requires Node.js 20+, pnpm, Python 3.12 and Docker.

```bash
git clone https://github.com/rithvin-us/wwe-OS.git
cd wwe-OS
cp .env.example .env            # set DJANGO_SECRET_KEY, GEMINI_API_KEY

docker compose up -d            # Postgres 5432, Redis 6379, Mailpit 8025
pnpm install
pip install -r platform/requirements.txt -r platform/requirements-dev.txt
cd platform && python manage.py migrate && cd ..

pnpm dev                        # web :3000, API :8000, Face-AI :9000
```

API docs are served at http://localhost:8000/api/v1/docs/. Face-AI also needs `services/face-ai/requirements-ml.txt`.

### Quality gates

CI runs these on every push and pull request. Run them before opening a PR:

```bash
pnpm exec biome ci .
pnpm --filter web lint
pnpm exec tsc --noEmit -p apps/web/tsconfig.json
pnpm --filter web test
pnpm --filter web build

python -m ruff check . && python -m ruff format --check .
cd platform && python manage.py check && pytest
```

`python -m pre_commit run --all-files` runs Ruff, Biome, Gitleaks and the hygiene hooks locally.

### Repository layout

```
apps/        web (Next.js), mobile (Expo); admin and employee are placeholders
platform/    Django kernel: auth, tenancy, permissions, audit, workflow, ai, storage, search, ...
modules/     hr, purchase, finance, documents, contracts, assets, inventory (+ unbuilt shells)
services/    face-ai, telegram-bot; ocr, email-service, scheduler, ai-engine are scaffolds
packages/    design-system, ui, icons, charts, theme, sdk, shared-types, utils
database/    infrastructure/    scripts/    docs/
```

Business logic lives only in `modules/`, and modules never import each other; they use platform contracts and domain events. No module calls an AI provider directly. Tenant-owned data is tenant-scoped. Each service in `services/` deploys on its own and talks to the API over HTTP or a queue.

## Documentation

- [Self-hosting the backend](docs/deployment/self-host.md) (Docker Compose, Cloudflare Tunnel, backups, monitoring), [Render deployment](docs/deployment/backend.md) and [Cloudflare Tunnel setup](docs/deployment/cloudflare-tunnel-setup.md)
- [Production readiness checklist](docs/roadmap/development-roadmap.md#7-production-readiness-checklist)
- [Platform kernel](docs/architecture/platform-kernel.md) and [architecture series](docs/architecture/01-project-overview.md)
- [Module blueprints](docs/modules/) and [engineering specs](docs/specs/)
- [Design Bible](docs/design/design-bible.md)
- [Security policy](SECURITY.md)

Commits follow Conventional Commits (`feat(hr): ...`). Architectural decisions are recorded in [`docs/adr/`](docs/adr/).

## License

Proprietary. All rights reserved. Copyright 2026 Water Works Engineering.
