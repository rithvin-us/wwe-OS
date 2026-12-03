# WWE OS — Development Roadmap

The master planning document: build order, dependencies, risk, cost, time,
branching, documentation structure, readiness checklist, and an honest
review of what's missing and what could be better. Companion to
`docs/specs/*.md` (technical detail per module) and
`docs/roadmap/single-operator-plan.md` (product direction).

**How to read "Status"**: _Built_ means real code exists, is tested, and
passed the full verification gate (§ below) in this repository. _Planned_
means a spec exists (`docs/specs/`) but no code. Nothing in between is
claimed — a partial build is labeled partial, explicitly.

---

## 1. What's actually built, right now

_Last updated 2026-12-03. The current work plan is the "WWE OS: from 4.5/10
to 10/10 ERP" plan; its live hand-off is
[`next-session.md`](next-session.md), which wins where the two disagree._

| Area | Status |
| --- | --- |
| Platform kernel (~26 capability apps: auth, users, roles, permissions, tenancy, audit, notifications, storage, search, tagging, reporting, workflow, automation, ai, periods, sequences, …) | **Built.** Cookie-based BFF auth, JWT rotation and blacklist, brute-force lockout. Critical event subscribers and the `sequences` capability added in Phase 2 (ADR-0003). |
| Frontend shell (sidebar, header, command palette, login, executive dashboard) | **Built.** Dashboard reads live data; unwired areas show honest blanks. |
| HR | **Built.** Migrated in from the standalone HR Automation app (`docs/specs/hr-migration.md`): employees, attendance, payroll, statutory registers, leave, onboarding, expenses, face check-in. |
| Purchase | **Built.** Telegram OCR ingestion, review queue, vendors, payment tracking. |
| Invoices | **Built.** Generation, correction, cancellation, bulk import of historical scans, customers. |
| Ledger | **In progress (Phase 2).** Models, posting service, reversals and chart of accounts built; automatic postings, receipts, bank reconciliation and reports next. |
| Documents (`/dms`) | **Built.** |
| Delivery Challans (`/assets`) | **Built.** Automatic numbering from `sequences`. |
| Contracts | **Built**, reachable by URL and dashboard alerts, not in the sidebar. |
| Inventory | **Built**, deliberately dormant (out of scope). |
| Reports, Business Timeline | **Built.** |
| Automation | **Backend only.** The web and mobile tab was removed (PR #87); `automation_run_due` still runs saved rules. |
| Face-AI (`services/face-ai`) | **Built.** ArcFace/MTCNN with liveness. |
| Telegram bot (`services/telegram-bot`) | **Built.** |
| Mobile | Capacitor Android wrapper ships; Expo app (`apps/mobile`) in progress. |
| Self-hosted production (Docker Compose + Cloudflare Tunnel) | **Built (Phase 1)**, not yet switched over from Render. Server: the office PC. |
| CI | **Built.** Biome, ESLint, Ruff, `tsc`, web build, Vitest, `pytest`, gitleaks, audit, CodeQL. |

About 940 backend tests; web has 10 Vitest files. E2E (Playwright) and
property-based ledger tests are Phase 7.

---

## 2. Phases

| Phase | Scope | Status |
| --- | --- | --- |
| 0 | Security and correctness fixes | Done (PRs #83, #84) |
| 1 | Self-hosted production stack | Done (PR #85) |
| 2 | Accounting core: ledger, postings, receipts and payments, HDFC bank reconciliation, reports, nightly ledger check | In progress: steps 1–2 done (PRs #87, #89) |
| 3 | Purchase orders, delivery confirmation, bill lines, three-way match, duplicate block, vendor fields | Planned |
| 4 | GSTR-1 JSON, GSTR-3B from the ledger, e-way bills | Planned |
| 5 | Month-end close checklist, ledger-fed executive dashboard | Planned |
| 6 | Design Bible cleanup, forms, accessibility, mobile, navigation | Planned |
| 7 | CI hardening, Playwright E2E, Hypothesis ledger tests, coverage, CODEOWNERS | Planned |

Decisions taken: the ledger is built in-app; GSTR-1/3B exports and e-way
bills, no e-invoicing; customers deduct GST TDS (section 51) only; HDFC is the
first bank statement format; the server is the office PC.

---

## 3. Build order

Follow [`next-session.md`](next-session.md): operator actions first, then the
next Phase 2 step. Sections 4–12 below are the original July 2026 planning
notes, kept for their reasoning; their status claims are historical.

---

## 4. Time estimates

Honest ranges, not commitments — this platform has one contributor context
(you + AI pairing), so "days" here means focused work sessions, not
calendar time with a team.

| Item                                                  | Estimate  | Confidence                                                                          |
| ----------------------------------------------------- | --------- | ----------------------------------------------------------------------------------- |
| Google/Microsoft SSO                                  | 1–2 days  | High — pattern is well understood, provider SDK integration is the only unknown     |
| HR integration Phase 0 (discovery)                    | 0.5 day   | High — it's a conversation/investigation, not code                                  |
| HR integration Phase 1 (read-only API)                | 2–5 days  | **Low** — entirely depends on what Phase 0 discovers                                |
| Document Management (core CRUD + versions, no search) | 3–5 days  | Medium                                                                              |
| CI/CD workflow                                        | 0.5–1 day | High                                                                                |
| AI Layer gateway                                      | 2–3 days  | Medium — depends on confirming actual model availability/pricing first              |
| Reports module (core, no scheduling)                  | 3–5 days  | Medium                                                                              |
| Native mobile app (dashboard + purchase review only)  | 5–10 days | **Low** — first mobile screens always take longer than later ones                   |
| Full production deployment (Render + Vercel, live)    | 1–2 days  | Medium — designed, execution risk is in account/DNS/environment specifics, not code |

---

## 5. Risk analysis

| Risk                                                                             | Likelihood                                  | Impact                                                              | Mitigation                                                                                                                      |
| -------------------------------------------------------------------------------- | ------------------------------------------- | ------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| "GPT-5 mini" as specified may not be a real/available model                      | Possible                                    | Low — the gateway design doesn't hardcode it                        | Verify actual OpenAI model availability/pricing before AI Layer implementation; flagged in `docs/specs/ai-layer.md`             |
| A developer's local `.env` (real API keys/model names) leaks into the test suite | **Happened once, now fixed**                | High while unfixed — burns real API quota, non-deterministic tests  | `config/settings_test.py` now hard-pins `AI_DEFAULT_MODEL="mock"` and clears the API keys, independent of what `.env` contains  |
| HR integration scope is unknown (no discovery done yet)                          | Certain                                     | Medium — time estimate for this phase is genuinely low-confidence   | Phase 0 discovery before any commitment (§ HR spec)                                                                             |
| Docker daemon unavailable in this session — full container run unverified        | Known, scoped                               | Low — `docker compose config` validated; migrations are DB-agnostic | Run `docker compose up -d --build` + smoke test at the next opportunity Docker is available                                     |
| Single point of failure (one operator, no backup admin)                          | Inherent to the confirmed product direction | Medium                                                              | Accepted tradeoff per `docs/roadmap/single-operator-plan.md` — RBAC/multi-user is dormant, not deleted, for exactly this reason |

---

## 6. Missing components review

Real gaps found or already known, stated plainly:

1. **No production deployment has been verified this session.** Render/Vercel
   configs are designed (`docs/deployment/backend.md`); whether a live
   deployment currently exists wasn't re-checked as part of this pass —
   confirm directly with the hosting dashboards rather than trusting this
   document's history.
2. **`packages/sdk`, `packages/utils`, `packages/config` are empty
   placeholders** — fine for now (nothing needs them yet), but will need
   real content once the mobile app or a second frontend consumer exists.
3. **No performance, load, or dedicated security testing beyond this
   pass's manual review** — see `docs/specs/testing-strategy.md` §§ 15–16
   and `SECURITY.md` (repo root) for what was actually checked.
4. **`services/*` (ai-engine, email-service, ocr, scheduler, webhook-engine,
   worker) are Dockerfile + empty `src/`/`tests/` scaffolding** — only
   `telegram-bot` is implemented. No test coverage exists for any of them
   because there's no code to test yet.
5. **Vendor auto-matching is exact-name-only** — a minor, known limitation
   in the Purchase module (`docs/specs/purchase.md` § 20).
6. **No Google/Microsoft SSO** — email+password auth is real; social
   sign-in is the remaining auth gap (§ 3, item 5).
7. **Contracts and Inventory are fully built (backend + tested + frontend
   route) but excluded from the app registry** (`apps/web/src/config/
modules.ts`) — Inventory deliberately (commit `aaee965`), Contracts for
   an undocumented reason. Worth a deliberate decision on whether either
   should be exposed in the sidebar/command palette.

---

## 7. Production readiness checklist

| Item                                                                                            | Status                                                                                                                                                                          |
| ----------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `ruff check` clean (frontend + backend)                                                         | ✅ Pass                                                                                                                                                                         |
| `manage.py check` clean                                                                         | ✅ Pass                                                                                                                                                                         |
| `pytest` — 200/200 passing                                                                      | ✅ Pass                                                                                                                                                                         |
| `pnpm lint` (ESLint)                                                                            | ✅ Pass                                                                                                                                                                         |
| `pnpm format:check` (Prettier)                                                                  | ✅ Pass                                                                                                                                                                         |
| `pnpm --filter web build`                                                                       | ✅ Pass                                                                                                                                                                         |
| `pre-commit run --all-files`                                                                    | ✅ Pass — was previously configured but empty (`repos: []`, a silent no-op); now runs real checks                                                                               |
| Live `docker compose up` + container smoke test                                                 | ⬜ **Not re-verified this pass** — `docker-compose.yml` was edited (see `SECURITY.md`), re-run before relying on it                                                             |
| Tenant/company bootstrap flow                                                                   | ✅ **Done** — first registration auto-bootstraps the tenant and becomes Owner                                                                                                   |
| Durable document storage                                                                        | ✅ **Built and in use** (`platform/storage`, local + R2/S3 backends)                                                                                                            |
| CI pipeline running these checks automatically                                                  | ✅ **Done** — `ci.yml` runs lint (frontend + Python) + `manage.py check` + pytest on every push/PR                                                                              |
| Production deployment executed (Render/Vercel/DB provisioned)                                   | ❔ **Not verified this pass** — check hosting dashboards directly, don't trust this doc                                                                                         |
| Secrets rotated from local-dev defaults (`INGESTION_SERVICE_TOKENS`, `DJANGO_SECRET_KEY`, etc.) | 🔴 **Action required** — real-looking credentials were found hardcoded in `docker-compose.yml` (committed to git since the first commit) and must be rotated; see `SECURITY.md` |

**This platform's foundation is verified and green as of this pass** —
production-readiness beyond that is a decision the operator makes, not
something this document can certify, since a live deployment wasn't
re-checked as part of this audit. See `SECURITY.md` for the
credential-rotation item above before any deploy.

---

## 8. Cost analysis

Modeled estimates, not quotes — infrastructure pricing changes, and this
should be re-checked against current provider pricing before committing to
a budget.

| Item                                                               | Estimated monthly cost                                | Notes                                                                                                                                                                                                                            |
| ------------------------------------------------------------------ | ----------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Render (backend, hobby/starter tier)                               | $0–7                                                  | Free tier sleeps on inactivity; a paid starter tier avoids that for a real single-operator user                                                                                                                                  |
| Vercel (frontend)                                                  | $0                                                    | Free tier is sufficient at this scale                                                                                                                                                                                            |
| Managed PostgreSQL                                                 | $0–15                                                 | Depends on provider; Supabase Postgres (in use), or Render's own managed Postgres                                                                                                                    |
| Redis                                                              | $0                                                    | Render's free Redis tier or a small managed instance                                                                                                                                                                             |
| OpenAI (OCR, vision calls)                                         | **Needs verification**                                | Depends on actual receipt volume × actual current vision-model pricing; the brief's $5–6/month target is achievable at low volume (tens of receipts/month) but must be checked against real, current OpenAI pricing, not assumed |
| Anthropic (Claude Haiku daily insights, Sonnet for rare reasoning) | **Needs verification**                                | Same caveat — daily-batch Haiku calls are cheap by design (§ `ai-layer.md`), but confirm current pricing before committing to a number                                                                                           |
| Telegram Bot API                                                   | $0                                                    | Free                                                                                                                                                                                                                             |
| **Total estimated range**                                          | **$0–25/month infra + AI costs pending verification** | The infra side is genuinely near-zero at this scale; AI is the one line item that needs real numbers before the brief's $5–6/month target can be confirmed or adjusted                                                           |

---

## 9. Git branch strategy

Recommended, given a single primary contributor (you, pairing with AI
sessions) rather than a large team:

- **Trunk-based, not Git Flow.** `main` is always deployable (once § 7 is
  fully green). No long-lived `develop` branch — it adds process overhead
  this team size doesn't need.
- **Short-lived feature branches per stage/module**: `feat/<module>-<scope>`
  (e.g. `feat/purchase-review-ui`, `feat/sso-google`), matching the
  Conventional Commits scope already used in commit messages. Merge to
  `main` when a stage's verification gate is green — this repo's own Stage
  1/Stage 2 work is the reference: `feat/platform-foundation` branch,
  merged once the full gate passed.
- **No release branches** — not needed until there's a reason to support
  multiple production versions simultaneously (there isn't one yet).
- **Tag on deploy**, not on merge — a lightweight `vYYYY.MM.DD` or semantic
  tag when something is actually pushed to production, so "what's live"
  is always answerable from git alone.

---

## 10. Documentation structure

```
docs/
  architecture/         Platform kernel, auth, RBAC — how the built system works.
  api/                  The API reference (platform-api.md).
  deployment/            How to run/deploy the backend.
  design/                The design bible — UI law.
  development/            Onboarding guide.
  modules/               Business blueprints per module (purpose, KPIs, permissions) —
                         written before implementation, define what a module is for.
  specs/                 Technical specs per module (this stage's addition) — the
                         20-point engineering detail underneath each blueprint,
                         honestly marked built vs. planned.
  roadmap/               Product direction (single-operator-plan.md) and this
                         document — build order, risk, cost, readiness.
  adr/                   Architecture Decision Records for anything structural.
```

The split between `modules/` (business blueprint) and `specs/` (technical
spec) is deliberate: a blueprint answers "what is this for and who uses
it," written once, rarely changes. A spec answers "how is this actually
built," and should be kept honest about built-vs-planned as work
progresses — `modules/*.md` files are not rewritten as code lands; the
corresponding `specs/*.md` file is.

---

## 11. Architecture review

**What's working well:**

- The layered pattern (api → service → repository → model, one capability
  per Django app, modules never importing each other) held up exactly as
  designed when a second real feature (Purchase) was built on it — no
  platform code needed to change shape, only extend (new `MODULE_APPS`
  entry, new permission registry, new event subscribers).
- The event bus + audit-via-subscription pattern meant Purchase's audit
  trail required zero changes to `platform/audit` — it just subscribed.
  This is the architecture doing its job.
- The error contract, once actually exercised end-to-end (not just unit
  tested), revealed a real inconsistency (DRF's default 400 vs. the
  documented 422) that's now fixed platform-wide, not just patched for one
  view. This is what "systematic debugging" is supposed to produce — a
  session tests, finds a real gap, and fixes it at the right layer, not
  where it happened to surface.

**What's genuinely weak or unproven:**

- **Zero features have been used by a real second person or in a real
  multi-tenant scenario.** The tenant-isolation tests pass, but they're
  the only evidence this works — there is no production traffic to learn
  from yet.
- **The permission-sync ordering fix (`MODULE_APPS` placed before `roles`
  in `INSTALLED_APPS`) is correct but fragile** — it depends on list order
  in one settings file being remembered by whoever adds the next module.
  Worth a code comment (added) and, eventually, a test that asserts Owner's
  permission count matches the total Permission row count, so a future
  ordering mistake fails loudly instead of silently under-granting Owner.
- **The single-tenant assumption in `_resolve_ingest_tenant()`** works
  today and will break the moment a second tenant is created for any
  reason (including accidentally, via the Django admin) — it fails loudly
  (a `ConflictError`), which is the right failure mode, but it is a real
  constraint worth remembering before, e.g., ever testing against a second
  company's data in the same database.

**Overall**: the foundation is sound and the one real feature built on it
proves the pattern, not just the theory. The gaps are honest and known, not
hidden — which is the state you want before scaling up module count.

---

## 12. Suggestions for improvement

Tenant bootstrap, CI, and the Purchase review queue (formerly items here)
are done — see § 1. Current suggestions:

1. **Rotate the credentials found hardcoded in `docker-compose.yml`**
   (Telegram bot token, Gemini API key) — see `SECURITY.md`. Highest
   priority open item from this pass.
2. **Add a test that Owner's permission set equals the full Permission
   table** — turns the fragile `INSTALLED_APPS` ordering (§ 11) into a
   loud failure instead of a silent one if it's ever gotten wrong. Still
   not built.
3. **Decide on Contracts/Inventory app-registry visibility** (§ 6, item 7)
   — both are fully built and tested; only a sidebar entry is missing.
4. **Verify AI provider pricing/model availability** — the cost table in
   § 8 needs confirming against current reality, not this document's
   possibly-stale knowledge.
5. **Give `services/*` (ai-engine, email-service, ocr, scheduler,
   webhook-engine, worker) real implementations** — they're currently
   Dockerfile + empty scaffolding; `telegram-bot` is the only one built,
   and is the reference pattern to follow.
