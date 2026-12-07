# WWE OS — Complete System Design & End-to-End Workflow Guide

> **Who this guide is for:** You — the creator of WWE OS, as well as any future developer, reviewer, or interviewer who wants to understand **how the entire ERP works from first principles**, without drowning in jargon.
>
> Every file path, component name, API route, and workflow below reflects the actual codebase in this repository.

---

## 1. The 30-Second Mental Model

Think of a real company like a **city**:

- Every city needs shared infrastructure first: **power, water, roads, police, ID cards, post office, and records**.
- Only *after* that infrastructure exists can you open specialized buildings on top of it: **HR office, Finance office, Purchasing desk, Warehouse, Document vault**.

**WWE OS** (Water Works Engineering OS) is built the exact same way:

1. **`platform/` (The City Infrastructure / "Kernel")**
   Handles login, permissions, multi-company isolation, file storage, audit logs, notifications, background workflows, AI calls, and document numbering. **Zero business logic lives here.**
2. **`modules/` (The Business Departments)**
   `hr`, `purchase`, `finance`, `documents`, `contracts`, `assets` (Delivery Challans), and `inventory`. Each module owns its own rules and database tables, and **modules never import each other directly**.
3. **`apps/` (The Doors People Walk Through)**
   - `apps/web`: The Next.js 16 web application (and Capacitor Android wrapper).
   - `apps/mobile`: The Expo / React Native mobile app workstream.
4. **`services/` (Specialist External Workers)**
   Standalone Python services that deploy separately and talk to Django over HTTP:
   - `services/face-ai`: FastAPI biometric facial recognition + liveness detection.
   - `services/telegram-bot`: Telegram bot that takes receipt photos/PDFs, runs OCR, and posts purchase bills to the API.
5. **`packages/` (Shared UI & TypeScript Bricks)**
   `@bop/design-system`, `@bop/ui`, `@bop/icons`, `@bop/charts`, `@bop/theme`, `@bop/sdk`, `@bop/shared-types`, `@bop/config`, `@bop/utils`.

### Why a "Modular Monolith" Instead of 15 Microservices?

A common beginner trap is splitting every business area (`hr`, `finance`, `purchase`) into separate servers too early. That creates network failures, distributed transactions, and 10x deployment overhead.

Instead, WWE OS uses a **Modular Monolith**:
- **One Django process + one PostgreSQL database** for the core kernel and business modules, so financial operations (like issuing an invoice and posting to the ledger) can share **one atomic database transaction**.
- **Strict module boundaries** inside the codebase so `hr` cannot spaghetti-import `finance`.
- **Separate microservices *only* where workloads truly differ**:
  - `face-ai` loads heavy PyTorch/InsightFace/MTCNN ML models and runs near the office/GPU via Cloudflare Tunnel.
  - `telegram-bot` holds a long-lived Telegram polling/webhook connection and runs Gemini/PaddleOCR vision passes.

---

## 2. Repository Map — Where Everything Lives

```text
wwe-OS/
├── apps/
│   ├── web/                 # Next.js 16 (App Router) web app + BFF API proxy + Capacitor Android
│   └── mobile/              # Expo / React Native app
├── packages/                # Shared TypeScript packages (UI, icons, charts, design tokens, types)
├── platform/                # Django 6 + DRF kernel (NO business logic)
│   ├── config/              # settings.py, urls.py, health probes (/healthz, /readyz, /metrics)
│   ├── shared/              # BaseModel, TenantOwnedModel, event bus, service auth, ingest ports
│   ├── auth/                # JWT auth, lockout, password reset, sessions (app label: platform_auth)
│   ├── tenancy/             # Tenant, CompanyProfile, Subscription, TenantMiddleware
│   ├── users/, roles/, permissions/   # Identity & RBAC (syncs Owner role automatically)
│   ├── ai/                  # Centralized AI gateway (Gemini via httpx)
│   ├── storage/             # File vault abstraction (local disk or S3/Cloudflare R2)
│   ├── sequences/           # Locked, gap-free document numbering per Financial Year
│   ├── workflow/            # Crash-safe background pipeline engine (drained by pipeline_tick)
│   ├── audit/, auditor/, automation/, alerts/, briefing/, deadlines/, approvals/,
│   │   backups/, identity/, metadata/, notifications/, periods/, reporting/,
│   │   rules/, search/, tagging/
├── modules/                 # Business domains (installed into Django via MODULE_APPS)
│   ├── hr/                  # Employees, attendance, payroll, statutory registers, leave, face check-in
│   ├── purchase/            # Purchase bills ingested from Telegram/email/manual entry
│   ├── finance/             # Invoices, customers, bulk OCR import, accounting ledger (Phase 2)
│   ├── assets/              # Asset registry & Delivery Challan PDF generator (with SHA-256 hash)
│   ├── documents/           # Document Management System (DMS) + email attachment classification
│   ├── contracts/           # Contract lifecycle & expiry deadline scanning
│   └── inventory/           # Stock & spare parts (scaffolded / dormant in UI)
├── services/
│   ├── face-ai/             # FastAPI microservice (MTCNN + InsightFace ArcFace + liveness)
│   └── telegram-bot/        # Telegram bot (PaddleOCR + Gemini Vision OCR -> Django ingest API)
├── database/                # Backup/restore runbooks & DB tooling
├── infrastructure/          # Docker / deployment configuration
├── docs/                    # Architecture handbook, ADRs, module blueprints, specs, roadmaps
├── docker-compose.yml       # Local stack: Postgres 16, Redis 7, Mailpit, backend, telegram-bot, scheduler
└── render.yaml              # Render deployment blueprint
```

---

## 3. High-Level System Architecture & Network Flow

Here is how all moving pieces connect in production (and locally via `pnpm dev` / `docker compose`):

```mermaid
flowchart TB
    subgraph Clients["User Devices"]
        Browser["Web Browser"]
        Android["Android App (Capacitor)"]
        TelegramUser["Field / Accounts Staff on Telegram"]
    end

    subgraph Edge["Frontend & BFF Layer (Vercel / Next.js 16 :3000)"]
        NextProxy["Edge Gate (proxy.ts)"]
        NextApp["Next.js App Router Pages & React Server Components"]
        NextAPI["Next.js /api/* BFF Routes (httpOnly JWT cookies)"]
    end

    subgraph Core["Core Backend (Render or Self-Hosted Docker :8000)"]
        Django["Django 6 + DRF (/api/v1/*)<br/>Platform Kernel + Business Modules"]
        Scheduler["Scheduler Worker<br/>(manage.py pipeline_tick --loop)"]
    end

    subgraph Workers["Isolated Specialist Services"]
        Bot["Telegram Bot Worker<br/>(services/telegram-bot)"]
        FaceAI["Face-AI FastAPI (:9000)<br/>MTCNN + ArcFace via Cloudflare Tunnel"]
    end

    subgraph Data["State & External APIs"]
        PG[("PostgreSQL 16<br/>Single System of Record")]
        Redis[("Redis 7<br/>Cache, Throttling, Lockout")]
        Storage["Object Storage<br/>(.storage locally or S3 / R2)"]
        Gemini["Google Gemini API<br/>(Vision OCR + Rithu AI)"]
    end

    Browser --> NextProxy --> NextApp
    Android --> NextProxy
    NextApp --> NextAPI
    NextAPI -->|"Authorization: Bearer JWT"| Django

    TelegramUser -->|"Receipt photo / PDF"| Bot
    Bot -->|"OCR extraction"| Gemini
    Bot -->|"Authorization: Service token"| Django

    Django -->|"X-API-Key over TLS"| FaceAI
    Django -->|"AI gateway (httpx)"| Gemini
    Django --> PG
    Django --> Redis
    Django --> Storage

    Scheduler -->|"Polls & runs workflow jobs"| PG
    Scheduler -->|"Bulk OCR / automation"| Gemini
    Scheduler --> Storage
```

### Why the Browser Talks to Next.js First (The BFF Pattern)

Notice that the browser does **not** store JWT tokens in `localStorage` or call Django directly with tokens from client JavaScript:

1. Next.js acts as a **BFF (Backend-for-Frontend)**.
2. When you log in, Next.js receives the `access` and `refresh` JWTs from Django and locks them inside **`httpOnly` cookies** (`apps/web/src/app/api/auth/login/route.ts`).
3. Client-side JavaScript **cannot read `httpOnly` cookies**, which protects sessions against XSS attacks by construction.
4. When Next.js Server Components or `/api/*` routes call Django (`djangoFetch`), Next.js reads the cookie on the server side and attaches `Authorization: Bearer <access_token>`.

---

## 4. The Architectural Rules (How Cleanliness Is Enforced)

### Rule 1: Strict Dependency Direction

```text
apps/       ──►  packages/
  │                  ▲
  ▼                  │
modules/    ──►  platform/  ──►  (nothing internal)
  │
  ▼  (HTTP API / Service token only)
services/
```

- **`platform/`** never imports from `modules/`.
- **`modules/`** never import from each other (for example, `modules/hr` can never `import` a model or service from `modules/finance`).
- **`services/`** (`face-ai`, `telegram-bot`) share **zero Python code** with `platform/` or `modules/`. They only communicate over HTTP APIs.

### Rule 2: Load-Bearing `INSTALLED_APPS` Order (`platform/config/settings.py`)

Even though business modules live in `modules/`, Django loads them into a single project by inserting `modules/` onto `sys.path` and splitting `INSTALLED_APPS` into three exact phases:

1. `PLATFORM_APPS_BEFORE_MODULES` (`shared`, `tenancy`, `users`, `auth`, `permissions`, `storage`, `periods`, `sequences`, `ai`, `workflow`, ...)
2. `MODULE_APPS` (`hr.backend`, `purchase.backend`, `documents.backend`, `contracts.backend`, `inventory.backend`, `assets.backend`, `finance.backend`)
3. `PLATFORM_APPS_AFTER_MODULES` (`roles`, `audit`, `notifications`)

**Why this order matters:**
When Django finishes running migrations (`post_migrate`), `permissions` must already be ready before modules register their permissions, and `roles` (which automatically grants the **Owner** role every permission in the database) must run **after** all modules have registered theirs.

### Rule 3: Single-Operator Mode Without Deleting Enterprise Foundations

Currently, WWE OS runs in **single-operator mode** (one Owner covers HR, IT, and Accounts):
- Admin screens (`Users`, `Roles`, `Permissions`, `Audit`) are hidden from the sidebar (`ADMIN_PAGES` in `apps/web/src/config/navigation.ts`).
- Company identity is centralized in a single file: `apps/web/src/config/company.ts`.
- Yet **multi-tenancy and RBAC remain active underneath** in the backend—so adding a second employee or a second company tenant later is a configuration/UI step, not a rewrite.

---

## 5. Core Platform Mechanics (Deep Technical, Explained Simply)

### 5.1 Authentication & Session Lifecycle

```mermaid
sequenceDiagram
    actor User
    participant Edge as Next.js proxy.ts
    participant BFF as Next.js /api/auth/login
    participant API as Django /api/v1/auth/login/
    participant DB as Postgres + Redis

    User->>Edge: Visit / (or any protected page)
    Edge->>Edge: Check access_token / refresh_token cookies
    alt No cookies at all
        Edge-->>User: Redirect to /login
    end

    User->>BFF: POST email + password
    BFF->>API: POST /api/v1/auth/login/
    API->>DB: Verify credentials & check exponential lockout
    DB-->>API: Valid user + tenant
    API-->>BFF: { success: true, data: { access (15m), refresh (7d/30d) } }
    BFF-->>User: Set httpOnly cookies + return { success: true }

    Note over User,API: Later requests from Next.js server/API routes
    BFF->>API: djangoFetch with Authorization: Bearer access_token
    API->>API: PlatformJWTAuthentication validates JWT & binds Tenant to thread-local
```

- **Stateless API:** Django has no Django session middleware. Every request carries a JWT (`PlatformJWTAuthentication`) or, for background bots, a `Service <token>` header validated against `INGESTION_SERVICE_TOKENS`.
- **Brute-force protection:** Login failures trigger exponential backoff lockout (using Redis in multi-worker setups), capped by `AUTH_LOCKOUT_MAX_BACKOFF_SECONDS` (default 24h) so an operator is never permanently bricked.
- **Bootstrap safety:** `REGISTRATION_ENABLED` defaults to `False` in production so nobody on the internet can register an account on a live single-operator instance.

### 5.2 Row-Level Multi-Tenancy (`platform/tenancy` + `platform/shared`)

How does the system guarantee Company A can never see Company B's invoices?

1. Every business model inherits from `TenantOwnedModel` (which itself inherits `BaseModel`: UUID primary key, `created_at`, `updated_at`, and soft-delete support).
2. When a request is authenticated, `PlatformJWTAuthentication` / `TenantMiddleware` extracts the user's `tenant` and stores it in a **thread-local request context** (`platform/shared/context.py`).
3. Every `TenantOwnedModel` uses `TenantManager`:
   - Every `.objects.filter(...)` automatically injects `WHERE tenant_id = current_tenant_id`.
   - Every `.save()` automatically stamps `tenant_id` if unset.

So developers don't have to remember `.filter(tenant=request.tenant)` on every query—isolation is automatic.

### 5.3 The Event Bus (`platform/shared/events.py`) — Two Safety Tiers

Since modules cannot import each other, how do cross-module actions happen? Via `publish(event_name, **payload)`.

WWE OS implements **two distinct kinds of subscribers** (ADR-0003):

| Subscriber Kind | When It's Used | Transaction Behavior | If It Fails |
| :--- | :--- | :--- | :--- |
| **Ordinary** (`critical=False`) | Audit logs, search indexing, notifications | Runs inside its own **savepoint** after critical handlers | Logged & swallowed — **never breaks** the user's main save |
| **Critical** (`critical=True`) | Financial ledger posting when an invoice is issued | Must be published inside `transaction.atomic()` (otherwise raises `EventOutsideTransactionError`) | **Propagates error** — the entire invoice/bill save **rolls back** together |

This solves one of the hardest problems in ERP engineering: ensuring you **never** end up with an issued invoice that is missing its accounting journal entry, while also ensuring a slow search indexer never blocks saving a record.

### 5.4 Gap-Free Document Numbering (`platform/sequences/services.py`)

Tax authorities require sequential, gap-free invoice and Delivery Challan numbers per Indian Financial Year (April 1 – March 31, e.g., `2026-27`).

`SequenceService` enforces three rules:
1. **Reserve, don't guess:** `peek()` previews the next number without consuming it; `reserve()` claims it.
2. **Row-level locking:** Inside `transaction.atomic()`, `_locked_row()` runs `SELECT ... FOR UPDATE` (on PostgreSQL) on the `(tenant, key)` row so two concurrent requests can **never** receive the same number. If the outer transaction fails and rolls back, the number is automatically returned.
3. **Register wins over counter:** `max(counter, floor) + 1`, where `floor` is the highest number already in the module's table (including soft-deleted/printed records), so manual or imported numbers never cause collisions.

### 5.5 Background Workflow Engine (`platform/workflow`)

Slow tasks—like running Gemini OCR over 50 bulk-uploaded invoice scans—cannot run inside a normal HTTP request (which would time out or lose work if the server restarts).

Instead:
1. The API creates a workflow run in PostgreSQL (for example, `finance.invoice_import.ocr` defined in `modules/finance/backend/pipelines.py`) and returns immediately.
2. A separate worker container/process runs `python manage.py pipeline_tick --loop`.
3. It picks up pending steps, executes them (e.g., `InvoiceImportService.run_extraction`), handles retries (`max_attempts`), and records outputs durably in the database.

### 5.6 Centralized AI Gateway (`platform/ai/providers.py`)

No module ever installs the Gemini/OpenAI SDK or calls an LLM URL directly.
- Every module calls `AIService` in `platform/ai`.
- `providers.py` maintains a `MODELS` routing table and sends raw HTTP requests via `httpx`.
- It supports multimodal `AIImage` payloads (base64), tracks `input_tokens`, `output_tokens`, and `latency_ms`, and classifies `429` / `5xx` errors as retryable.

---

## 6. End-to-End Business Workflows (Step-by-Step)

### Workflow A: Biometric Face-AI Check-In & Owner Login

Used in two places: **Employee Attendance Check-in** (`/checkin`) and **Passwordless Owner Login** (`/login`).

```mermaid
sequenceDiagram
    actor Person
    participant Web as Next.js (/checkin or /api/auth/face/*)
    participant Django as Django (modules/hr or platform/auth)
    participant FaceAI as FastAPI Face-AI (:9000)
    participant DB as PostgreSQL

    Person->>Web: Captures selfie (+ optional burst frames ~400ms apart)
    Web->>Django: Forward image(s)
    Django->>FaceAI: POST /verify-face (Header: X-API-Key)
    FaceAI->>FaceAI: 1. MTCNN face detection & quality gates
    Note right of FaceAI: Rejects 422 if: no face, >1 face,<br/>too small, blurry, or side profile
    FaceAI->>FaceAI: 2. Liveness / anti-spoofing check
    FaceAI->>FaceAI: 3. InsightFace ArcFace -> 512-d embedding vector
    FaceAI-->>Django: { live: true, embedding: [0.012, ...] }
    Django->>DB: Load enrolled face templates for tenant
    Django->>Django: 1:N cosine similarity match locally
    alt Match above threshold
        Django-->>Web: Attendance punched (or JWT issued for Owner login)
    else No match / failed liveness
        Django-->>Web: Clear 401/422 reason
    end
```

**Important security design choice:** `Face-AI` is intentionally stateless—it **never** stores user photos or face templates. It converts a photo into a mathematical vector (`embed`) and checks liveness (`verify_liveness`). Django owns the database gallery and performs the cosine comparison locally, so biometric templates never leave your core database.

---

### Workflow B: Telegram Receipt Photo -> Gemini OCR -> Purchase Bill

Field or accounts staff can snap a photo or forward a PDF of a vendor bill directly in Telegram.

```mermaid
flowchart LR
    A["1. Staff sends photo/PDF<br/>to Telegram Bot"] --> B["2. services/telegram-bot/main.py<br/>Optional PaddleOCR pre-pass"]
    B --> C["3. Hybrid Gemini Vision OCR<br/>(gemini-pro-latest, 180s timeout)<br/>Extracts seller, GSTIN, invoice #, date, CGST/SGST/IGST, total"]
    C --> D["4. POST /api/v1/purchase/bills/ingest/<br/>Header: Authorization: Service &lt;token&gt;<br/>(up to 3 retries with backoff)"]
    D --> E["5. PurchaseBillService.ingest()<br/>Deduplicates on external_ref,<br/>saves file to StorageService,<br/>creates PurchaseBill"]
    E --> F["6. Staff reviews & confirms<br/>in Next.js /purchase UI"]
```

**What if a bill arrives by Email instead of Telegram?**
The `documents` module receives email attachments, classifies them, and routes purchase bills through the platform's ingest port (`shared.ingest.IngestKind.PURCHASE_BILL` in `modules/purchase/backend/ingest_port.py`). Notice how `documents` never imports `purchase`—the platform registry bridges them cleanly.

---

### Workflow C: Sales Invoice & Delivery Challan PDF Generation

When the operator creates an Invoice (`modules/finance`) or Delivery Challan (`modules/assets/backend/services/dc.py`):

1. Everything runs inside **`with transaction.atomic():`**.
2. `SequenceService.reserve()` locks the Financial Year counter (`finance.invoice/2026-27` or `assets.dc/2026-27`) and issues the next serial (`max(counter, floor) + 1`).
3. **For Invoices:** `COMPANY_GSTIN` (first 2 state code digits) is compared against the customer's state to automatically choose **CGST + SGST** (intra-state) vs **IGST** (inter-state / SEZ).
4. **For Delivery Challans:** `docxtpl` fills a `.docx` template -> converts it to PDF -> computes a **SHA-256 verification hash** -> saves the PDF through `StorageService` (local `.storage` or S3/R2).
5. If rendering or saving fails at any step, the atomic block rolls back and the reserved sequence number is given back automatically.

---

### Workflow D: Rithu AI — Grounded Company Co-Pilot

When the operator asks a question in the chat widget or `/assistant`:

1. Browser sends `{ question }` to Next.js `/api/ai/assistant` (`apps/web/src/app/api/ai/assistant/route.ts`).
2. Next.js attaches the operator's `httpOnly` JWT and forwards it via `djangoFetch` to Django `POST /api/v1/ai/assistant/`.
3. Django searches/retrieves **only records the authenticated user and tenant are allowed to see** (`platform/search` + module data), builds a grounded prompt, and calls Gemini via `platform/ai` (`AIService`).
4. The response returns `{ answer, sources: [{ title, url, index, excerpt }], grounded: true }` so the user can click straight into the source records rather than trusting unverified AI text.

---

### Workflow E: Scheduled Automation & Auditor Packages

`platform/tagging`, `platform/automation`, and `platform/auditor` work together across modules:
- Modules implement `collectible.py` adapters so records (bills, invoices, contracts, documents, DCs) can be tagged and discovered without breaking module isolation.
- Scheduled jobs (`automation_run_due`, `contracts_expiry_scan`, `alerts_check_due`, `backup_record`) gather tagged records into monthly reports and auditor-ready folders.

---

## 7. Frontend Architecture (`apps/web` + `packages/` + Mobile)

### Single Source of Truth for Apps & Navigation

- **`apps/web/src/config/modules.ts` (`APPS`)** defines every user-facing module (`HR`, `Purchases`, `Invoices`, `Documents`, `Delivery Challans`, `Reports`, `Business Timeline`, `Automation`). The sidebar, app launcher, and command palette all generate from this array.
- **`apps/web/src/config/navigation.ts`** structures the shell into `WORKSPACE` (Briefing, Assistant, Approvals, Deadlines), `CORE MODULES` (`APPS`), and `SYSTEM` (Assistant Settings, Backups, Maintenance, Settings).
- **`apps/web/src/config/dashboard.ts`** defines the Executive Dashboard (`/`) contract with explicit `live` / `error` / `unwired` states—so a failed API request is never disguised as `"—"` (empty/not built yet).

### UI & Design System Rules

- All tokens (colors, spacing, radii, typography) live in `packages/design-system/src/tokens.css` (governed by `docs/design/design-bible.md`).
- Components come from `@bop/ui`, icons from `@bop/icons`, charts from `@bop/charts`.
- Data fetching follows a split pattern:
  - **Server-side:** React Server Components call fetchers in `apps/web/src/lib/*`.
  - **Client-side:** Interactive screens use **TanStack Query** against Next.js `/api/*` BFF routes + **React Hook Form + Zod** for validation.
- **Android Packaging:** `apps/web/capacitor.config.ts` wraps the deployed web app into an Android APK built via GitHub Actions (`.github/workflows/android-build.yml`), while `apps/mobile` is the native Expo workstream.

---

## 8. Security, Observability & Quality Gates

### Production Safeguards Built In

| Mechanism | How It Protects WWE OS |
| :--- | :--- |
| **Startup secret guard** (`platform/config/settings.py`) | When `APP_ENV=production`, Django refuses to boot if `DJANGO_SECRET_KEY` is missing/placeholder or `DJANGO_DEBUG=True`. |
| **Cloudflare IP rate limiting** (`face-ai` & backend) | Reads `CF-Connecting-IP` behind Cloudflare Tunnel so rate limiting keys on the real client IP rather than Cloudflare's proxy IP. |
| **Health probes** (`platform/config/health.py`) | `/healthz` (liveness), `/readyz` (verifies PostgreSQL + cache connectivity), `/metrics` (Prometheus metrics gated by `METRICS_TOKEN`). |
| **Security scanning** (`.github/workflows/`) | Automated **CodeQL**, **Gitleaks** (secret scanning), dependency audits, and pre-commit hooks. |

### Local & CI Verification Gates

Every change is verified against both JS/TS and Python toolchains:
- **Frontend:** `pnpm exec oxlint .`, `pnpm exec biome ci .`, `pnpm --filter web lint`, `pnpm exec tsc --noEmit -p apps/web/tsconfig.json`, `pnpm --filter web test` (Vitest), `pnpm --filter web build`.
- **Backend:** `python -m ruff check .`, `python -m ruff format --check .`, `cd platform && python manage.py check && pytest`.

---

## 9. Current Project Stage & Roadmap Context

Per [docs/roadmap/next-session.md](../roadmap/next-session.md):
- **Completed:** Phases 0 & 1 (security hardening, self-hosted Docker + Cloudflare Tunnel stack, core modules live: HR, Purchases, Invoices, Documents, Contracts, Delivery Challans, Automation, Rithu AI, Face-AI, Telegram Bot).
- **Active (Phase 2 — Accounting Core):** Critical transactional event subscribers (`platform/shared/events.py`), unified `platform/sequences`, double-entry ledger (`Account`, `JournalEntry`, `JournalLine` with immutable reversal entries), receipts/payments with TDS/retention deductions, bank CSV reconciliation, and financial statements (Trial Balance, P&L, Balance Sheet).
- **Upcoming (Phases 3–7):** Purchase Orders & 3-way matching, GSTR-1/GSTR-3B & e-way bills, month-end close checklist, Design Bible UI polish, and full E2E/property-based testing (Playwright + Hypothesis).
