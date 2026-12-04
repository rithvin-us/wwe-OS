# n8n Integration & Automation Implementation Plan (`WWE OS`)

> **Goal:** Turn **n8n** (running in your local lab first, then alongside your self-hosted stack) into the **external connector and orchestration hub** for WWE OS—handling Email, WhatsApp, Google Drive, Calendar, Banking feeds, Vendor/Customer follow-ups, and Ops alerts—while keeping **all core business state, accounting invariants, GST rules, and sequences inside Django**.

---

## 1. Architecture & Boundary Contract

### High-Level Topology (Local Lab & Production)

```mermaid
flowchart LR
    subgraph External["External Services & Channels"]
        GM["Gmail / IMAP"]
        WA["WhatsApp Business"]
        GD["Google Drive / Scanner"]
        TG["Telegram / Slack"]
        GC["Google Calendar"]
        CA["CA / Auditor / Customers"]
    end

    subgraph Lab["Local Lab / Self-Hosted Server"]
        N8N["n8n Container (:5678)<br/>TZ=Asia/Kolkata"]
        CF["Cloudflare Tunnel (cloudflared)<br/>Zero Trust UI + /webhook/*"]
        WWE["WWE OS Backend (:8000)<br/>Django Kernel + Modules"]
        PG[("PostgreSQL (Supabase)")]
        R2[("Cloudflare R2 / .storage")]
    end

    GM -->|"IMAP / OAuth"| N8N
    WA -->|"Webhook"| CF --> N8N
    GD -->|"Watch folder / Upload"| N8N

    N8N -->|"Inbound: Authorization: Service &lt;token&gt;<br/>/api/v1/purchase/bills/ingest/<br/>/api/v1/documents/ingest/email/"| WWE
    WWE -->|"Outbound (Phase B):<br/>POST N8N_WEBHOOK_URL + HMAC-SHA256"| N8N

    N8N -->|"Reminders / PDFs / Briefings"| TG
    N8N -->|"Invoices / Chasers"| CA
    N8N -->|"Renewals"| GC

    WWE --> PG
    WWE --> R2
```

### The Golden Separation Rule

| Responsibility | Owner | Why |
| :--- | :--- | :--- |
| **External connectors & triggers** (Gmail, WhatsApp, Drive, Calendar, Slack, retry loops) | **n8n** | Pre-built OAuth/API nodes, visual debugging, zero bloat in Django. |
| **Financial & operational truth** (Invoice/DC sequences, GST CGST/SGST/IGST, double-entry ledger, HR payroll, RBAC, tenancy) | **WWE OS (Django)** | Enforced by `SequenceService`, `LedgerService`, `critical=True` transactions, and DB constraints. |

**Never** compute GST, generate invoice/DC numbers, or write directly to PostgreSQL from n8n. Always go through WWE OS HTTP endpoints.

---

## 2. Local Lab Setup (Step-by-Step)

### Step 2.1: Run n8n in Docker in Your Local Lab

Create a dedicated lab directory (for example `~/lab/n8n/` — outside `wwe-OS/` or in a separate compose file so lab state never pollutes git) with a `docker-compose.yml`:

```yaml
name: wwe-n8n-lab

services:
  n8n:
    image: docker.n8n.io/n8nio/n8n:latest
    container_name: wwe-n8n
    restart: unless-stopped
    ports:
      - "127.0.0.1:5678:5678"
    environment:
      - TZ=Asia/Kolkata
      - GENERIC_TIMEZONE=Asia/Kolkata
      - N8N_HOST=${N8N_HOST:-localhost}
      - N8N_PORT=5678
      - N8N_PROTOCOL=${N8N_PROTOCOL:-http}
      - WEBHOOK_URL=${N8N_WEBHOOK_URL_BASE:-http://localhost:5678/}
      # Generate once: openssl rand -hex 32  (BACK THIS UP — losing it breaks saved credentials!)
      - N8N_ENCRYPTION_KEY=${N8N_ENCRYPTION_KEY:?Set N8N_ENCRYPTION_KEY}
      # Prune old execution logs so local disk doesn't fill up
      - EXECUTIONS_DATA_PRUNE=true
      - EXECUTIONS_DATA_MAX_AGE=168
      - EXECUTIONS_DATA_PRUNE_MAX_COUNT=5000
      # Allow Code nodes to use crypto for HMAC verification
      - NODE_FUNCTION_ALLOW_BUILTIN=crypto
    extra_hosts:
      # Lets n8n reach WWE OS running locally on host :8000
      - "host.docker.internal:host-gateway"
    volumes:
      - n8n_data:/home/node/.n8n
      - ./shared-scans:/data/scans  # Optional local scanner drop folder

volumes:
  n8n_data:
```

> **Tip:** If WWE OS is running via `docker-compose.yml` on the same machine, either point n8n to `http://host.docker.internal:8000` or attach n8n to WWE OS's Docker network and call `http://backend:8000`.

### Step 2.2: Expose Webhooks Safely via Cloudflare Tunnel (Optional for External Callbacks)

When you test **WhatsApp Cloud API**, **Gmail Push**, or **Telegram webhooks** from the internet against your local lab:
1. Keep `ports: ["127.0.0.1:5678:5678"]` bound to **localhost only** (never open port `5678` on your router).
2. Route `n8n.<your-domain>` -> `http://localhost:5678` through `cloudflared`.
3. Put **Cloudflare Access (Zero Trust login)** in front of `https://n8n.<your-domain>/*`, with a **Bypass rule** *only* for `https://n8n.<your-domain>/webhook/*` (protected by HMAC/secret headers inside the workflow).

---

## 3. Authentication & Security Contract

### A. Inbound: n8n -> WWE OS

WWE OS already provides two authentication paths you should use intentionally:

1. **Service-Token Auth (Best for automated ingestion)**
   - Configured in WWE OS `.env` / `.env.prod`:
     ```env
     INGESTION_SERVICE_TOKENS=telegram-bot:<secret1>,email-service:<secret2>,n8n-connector:<secret3>
     ```
   - n8n sends header:
     ```http
     Authorization: Service <secret3>
     ```
   - **Already accepted by:**
     - `POST /api/v1/purchase/bills/ingest/` ([views.py](file:///home/rithvin/Projects/wwe-OS/modules/purchase/backend/api/views.py))
     - `GET /api/v1/purchase/bills/ingest/status/?telegram_user_id=...`
     - `POST /api/v1/documents/ingest/email/` ([email_views.py](file:///home/rithvin/Projects/wwe-OS/modules/documents/backend/api/email_views.py))
   - Or via the Next.js edge relay (`POST https://<web-url>/api/ingest/email` with header `x-email-ingest-secret: <EMAIL_INGEST_WEBHOOK_SECRET>`, implemented in [email/route.ts](file:///home/rithvin/Projects/wwe-OS/apps/web/src/app/api/ingest/email/route.ts)).
   - Protected by `IngestionRateThrottle` (`THROTTLE_INGESTION`, default `60/minute`) using `get_client_ip`.

2. **JWT Auth (For read/query endpoints like briefings, contracts, invoices, HR)**
   - Use an n8n sub-workflow or credential helper that calls `POST /api/v1/auth/login/` (or stores a refresh token and calls `/api/v1/auth/refresh/`) to attach `Authorization: Bearer <access_token>`.
   - **Suggestion:** Later, if n8n polls many read endpoints, consider adding a dedicated read-only service scope or machine user with minimal RBAC permissions instead of using the Owner's password in n8n.

### B. Outbound: WWE OS -> n8n (Recommended Phase B Addition)

Right now, [notifications/models.py](file:///home/rithvin/Projects/wwe-OS/platform/notifications/models.py) declares `Channel.WEBHOOK`, and [notifications/services.py](file:///home/rithvin/Projects/wwe-OS/platform/notifications/services.py#L57-L62) logs `"delivery service pending"`.

When we wire outbound webhooks, use this exact contract:
- **Django settings:**
  - `N8N_WEBHOOK_URL` (e.g., `http://wwe-n8n:5678/webhook/wwe-events`)
  - `N8N_WEBHOOK_SECRET` (shared HMAC secret)
  - `N8N_WEBHOOK_EVENTS` (comma-separated allowlist or `*`)
- **Signed Request Headers:**
  - `X-WWE-Event`: e.g. `finance.invoice.generated`
  - `X-WWE-Delivery-ID`: UUID (for n8n idempotency)
  - `X-WWE-Timestamp`: Unix epoch seconds
  - `X-WWE-Signature`: `sha256=<HMAC_SHA256(secret, f"{timestamp}.{raw_body}")>`
- **Transaction Safety:** Subscribe as an **ordinary (`critical=False`)** subscriber on [shared/events.py](file:///home/rithvin/Projects/wwe-OS/platform/shared/events.py) (or enqueue a `platform/workflow` step) **after** commit (`transaction.on_commit`) so an unreachable n8n lab server **never** rolls back a Django invoice or bill write.

---

## 4. Detailed Implementation Plan (Phased)

### Phase A — Zero-Code Workflows (Start Immediately in Local Lab)

These require **zero edits to WWE OS**. Build and verify them in order:

#### Workflow A1: Email Inbox -> Auto-Classify Bills & Documents
- **Trigger:** Gmail / IMAP Trigger (`Poll every 2 min`, filter `has:attachment` or specific label like `ERP-Ingest`).
- **Transform (n8n Code / Move Binary Data):**
  - Read sender, subject, body text, and base64-encode each attachment.
- **Action:** `HTTP Request` -> `POST {{WWE_API_URL}}/api/v1/documents/ingest/email/`
  - Header: `Authorization: Service {{EMAIL_SERVICE_TOKEN}}`
  - Body:
    ```json
    {
      "sender": "vendor@example.com",
      "subject": "Invoice #INV-204 for Dec AMC",
      "body": "Please find attached...",
      "tags": ["email-ingest"],
      "attachments": [
        {
          "filename": "INV-204.pdf",
          "content_type": "application/pdf",
          "content_base64": "<base64>"
        }
      ]
    }
    ```
- **What WWE OS does automatically:** [email_views.py](file:///home/rithvin/Projects/wwe-OS/modules/documents/backend/api/email_views.py) routes purchase bills into **Purchases** (`shared.ingest.IngestKind.PURCHASE_BILL`) and archives other attachments into **Documents (DMS)**.
- **Post-step in n8n:** Label the email `WWE-Processed` (or move to `Processed` folder) so it isn't re-ingested.

#### Workflow A2: Google Drive / Office Scanner Folder -> Purchase Bills
- **Trigger:** Google Drive Trigger (new file in `/WWE-OS/Bills-To-Process`) or Local File Trigger (`./shared-scans`).
- **Action:** Optionally run Gemini OCR or send directly with `document_base64` to `POST {{WWE_API_URL}}/api/v1/purchase/bills/ingest/`
  - Header: `Authorization: Service {{N8N_SERVICE_TOKEN}}`
  - Body (matches `IngestBillSerializer` in [purchase_bill.py](file:///home/rithvin/Projects/wwe-OS/modules/purchase/backend/serializers/purchase_bill.py)):
    ```json
    {
      "source_channel": "gdrive",
      "external_ref": "gdrive:<file_id>:<md5Checksum>",
      "seller_name": "Pending OCR Processing",
      "currency": "INR",
      "document_base64": "<base64>",
      "tags": ["scanner"]
    }
    ```
- **Post-step in n8n:** Move file to `/WWE-OS/Bills-Archived/` and send Telegram confirmation with the returned `id` & `status`.

#### Workflow A3: Morning Operator Digest (08:30 AM IST Daily)
- **Trigger:** Schedule (`30 8 * * 1-6`, `Asia/Kolkata`).
- **Actions:**
  1. Authenticate via `/api/v1/auth/login/` (or refresh token).
  2. Fetch in parallel:
     - `GET /api/v1/briefing/`
     - `GET /api/v1/deadlines/`
     - `GET /api/v1/approvals/`
     - `GET /api/v1/purchase/bills/?status=needs_attention`
     - `GET /api/v1/contracts/?status=active` (filter `end_date` within 30 days)
  3. Format a clean digest (counts + top actionable items + direct links to `https://<web-url>/...`).
  4. Deliver via **Telegram** / **WhatsApp** / **Email**.

#### Workflow A4: Local Lab & Production Health Watchdog
- **Trigger:** Schedule (`Every 2 minutes`).
- **Actions:**
  - `GET {{WWE_API_URL}}/readyz` (expect HTTP `200` and `database: ok`).
  - `GET {{FACE_AI_URL}}/health` (expect `ready: true`).
  - Optional: check `GET {{WEB_URL}}/api/platform-status`.
- **On failure (with 2-consecutive-failures debounce in workflow static data):** Send an urgent Telegram/WhatsApp alert naming which service dropped, and send a "Recovered" message once `200` returns.

---

### Phase B — Event-Driven Workflows (Small Django Outbound Webhook Bridge)

Once local lab Phase A workflows are solid, add a small outbound dispatcher in `platform/notifications` (wiring `Channel.WEBHOOK` + subscribing to domain events via `transaction.on_commit` so it never slows or rolls back business writes).

Existing domain event constants ready to emit immediately:
- **Finance** ([finance/events/registry.py](file:///home/rithvin/Projects/wwe-OS/modules/finance/backend/events/registry.py)): `finance.invoice.generated`, `finance.invoice.updated`, `finance.invoice.cancelled`, `finance.invoice.imported`
- **Purchase** ([purchase/events/registry.py](file:///home/rithvin/Projects/wwe-OS/modules/purchase/backend/events/registry.py)): `purchase.bill.ingested`, `purchase.bill.processed`, `purchase.bill.needs_attention`, `purchase.bill.paid`, `purchase.bill.unpaid`
- **Contracts** ([contracts/events/registry.py](file:///home/rithvin/Projects/wwe-OS/modules/contracts/backend/events/registry.py)): `contracts.created`, `contracts.activated`, `contracts.expiring`, `contracts.expired`
- **Assets / DCs** ([assets/events/registry.py](file:///home/rithvin/Projects/wwe-OS/modules/assets/backend/events/registry.py)): `assets.created`, `assets.assigned`, `assets.returned` (plus DC generation event)

#### Workflow B1: Event Router + HMAC Signature Verifier (Sub-Workflow)
1. **Webhook Node:** `POST /webhook/wwe-events`
2. **Code Node (Verify HMAC):**
   - Check `X-WWE-Timestamp` is within ±300 seconds.
   - Compute `crypto.createHmac('sha256', $env.N8N_WEBHOOK_SECRET).update(`${ts}.${rawBody}`).digest('hex')` and compare with `crypto.timingSafeEqual`.
   - Reject invalid signatures with `401`.
3. **Switch Node:** Route on `X-WWE-Event` to specific sub-workflows below.

#### Workflow B2: Auto-Send Invoice / Delivery Challan PDF & Drive Mirror
- **Trigger:** `finance.invoice.generated` or DC generated.
- **Actions:**
  1. Download generated PDF from `/api/v1/finance/invoices/{id}/` or `/api/v1/assets/dcs/{id}/`.
  2. Upload a backup copy to Google Drive (`/WWE-OS/FY-2026-27/Invoices/` or `/Delivery-Challans/`).
  3. Email PDF to customer's billing email (or hold for a 1-click Telegram approval button before sending externally!).
  4. For Delivery Challans, send a WhatsApp message with DC number + SHA-256 verification hash to the site contact.

#### Workflow B3: Unpaid Invoice Payment Chaser
- **Trigger:** Daily at `10:00 AM IST` + event listener for `finance.invoice.generated` / payment events.
- **Actions:**
  - Query unpaid/on-hold invoices older than 7, 15, and 30 days.
  - Send templated reminder email (attaching the invoice PDF) / WhatsApp nudge, tagging the invoice or logging a note so the same tier isn't sent twice.

#### Workflow B4: Contract Renewal & Calendar Sync
- **Trigger:** `contracts.expiring` or `contracts.activated`.
- **Actions:**
  - Create a **Google Calendar** reminder event 30 days and 7 days before `end_date`.
  - Draft an AMC renewal email in Gmail Drafts (human-in-the-loop review before sending).

---

### Phase C — Workflows Unlocked by Roadmap Phases 2–4

As you complete the accounting/procurement/GST roadmap in [next-session.md](file:///home/rithvin/Projects/wwe-OS/docs/roadmap/next-session.md):

1. **WhatsApp Vendor Bill Bot (with Deduplication):**
   - Receive image/PDF on WhatsApp Business -> post to `/api/v1/purchase/bills/ingest/` with `source_channel: "whatsapp"` and `external_ref: "wa:<message_id>"` -> reply to sender with extracted vendor, invoice #, GST, and total.
2. **HDFC Bank CSV -> Auto-Reconciliation Pipeline (Phase 2):**
   - Watch Gmail for HDFC statement exports -> parse & push CSV to the bank reconciliation endpoint -> alert operator on Telegram only for unmatched entries.
3. **Monthly CA / Auditor Hand-Off Pack (Phases 2 & 4):**
   - On the 5th of every month: pull GSTR-1 JSON, GSTR-3B summary, Trial Balance, P&L, and tagged purchase/sales PDFs -> bundle into Google Drive `CA-Monthly/YYYY-MM/` -> email link + checklist to your Chartered Accountant.
4. **3-Way Match Discrepancy Escalation (Phase 3):**
   - When PO vs Delivery vs Bill flags a rate/quantity mismatch -> auto-draft a vendor query email/WhatsApp with the mismatched line items.

---

## 5. Practical Suggestions & Best Practices

1. **Always Use `external_ref` for Idempotency:**
   - n8n retries failed HTTP steps automatically. Pass a deterministic `external_ref` (e.g., `gmail:<msg_id>:<att_idx>`, `gdrive:<file_id>:<md5>`, `wa:<media_id>`) on every `/purchase/bills/ingest/` call so retries never create duplicate bills.
2. **Add a Global n8n "Error Trigger" Workflow First:**
   - Before building business workflows, create one `Error Trigger` workflow in n8n that sends failed workflow name, node name, and error message straight to your Telegram. Silent automation failures are worse than manual work.
3. **Respect Rate Limits & Batching:**
   - Django's `IngestionRateThrottle` defaults to `60/minute`. When backfilling 100 old emails or Drive PDFs, use n8n's `Loop Over Items` (batch size 1, 1.5s wait) + `Retry On Fail` (on `429`/`503`).
4. **Version-Control Workflow JSONs (Without Credentials):**
   - Store sanitized exported workflow JSONs in a folder (e.g., `infrastructure/n8n/workflows/` or a private ops repo) and run nightly `n8n export:workflow --all` alongside your database backup. Credentials stay encrypted only inside `n8n_data` using `N8N_ENCRYPTION_KEY`.
5. **Keep AI Extraction Centralized When Possible:**
   - Let WWE OS's `platform/ai` (`AIService`) or `services/telegram-bot` handle OCR extraction where built, rather than duplicating complex GST OCR prompts inside n8n nodes—this preserves `platform/ai`'s token/cost telemetry and single prompt source of truth.
6. **Human-in-the-Loop for External Customer Emails:**
   - For the first 2–4 weeks of Workflow B2/B3 (sending invoices or payment reminders to clients), either output to **Gmail Drafts** or use **Telegram inline "Approve & Send" buttons** via n8n before auto-sending live emails to customers.
7. **Watch Out for Local Lab vs. Prod Secrets:**
   - Use a separate `n8n-lab` token in local `INGESTION_SERVICE_TOKENS` and separate test vendor/customer records when testing workflows in the lab—never point an untested n8n loop at your production `DATABASE_URL` or live customer emails.

---

## 6. Quick Lab Readiness Checklist

- [ ] Spin up local `n8n` container (`TZ=Asia/Kolkata`, `N8N_ENCRYPTION_KEY` backed up safely).
- [ ] Add `n8n-connector:<secret>` to local `.env` `INGESTION_SERVICE_TOKENS`.
- [ ] Build the global **Error Trigger -> Telegram** workflow.
- [ ] Build & test **Workflow A4** (`/readyz` + Face-AI health watchdog).
- [ ] Build & test **Workflow A1** (Gmail/IMAP -> `/api/v1/documents/ingest/email/`).
- [ ] Build & test **Workflow A2** (Drive/Scanner -> `/api/v1/purchase/bills/ingest/`).
- [ ] Build & test **Workflow A3** (8:30 AM Morning Operator Digest).
- [ ] (Phase B) Wire `N8N_WEBHOOK_URL` + HMAC signing in `platform/notifications` & `platform/shared/events.py`.
