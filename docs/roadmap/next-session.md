# Next session: hand-off (written 2026-12-03)

The full plan is the "WWE OS: from 4.5/10 to 10/10 ERP" plan; its phases are
summarised below. Phases 0 and 1 are merged (PRs #83, #84, #85).

## Do first (operator actions, no code)

- [ ] **Run the production migrations.**
  - `tenancy 0003`: scrubs secrets out of tenant config.
  - `assets 0006`: makes DC numbers unique. It prints any duplicates it renames.
  - `purchase 0008`: adds the bill-list indexes.

  On Render, run:
  `cd platform && DATABASE_URL='<prod url>' python manage.py migrate`.
  The self-hosted stack runs migrations automatically on start.
- [ ] **Set `COMPANY_GSTIN`** on the backend. Until it is set, invoices to
  customers in other states still get CGST+SGST instead of IGST.
- [x] **Real web URL is `https://www.water-works.in`** (2026-12-08). It is
  now the Android app's default server URL (`apps/web/capacitor.config.ts`),
  so the `CAP_SERVER_URL` repo variable is optional. `render.yaml` CORS now
  lists it too (the browser only calls the web app's own `/api` routes, so
  CORS was never on the request path).
- [ ] **Check the first image build** from `deploy.yml`. It ran after
  PR #85 merged and is the first real Docker build: nothing has been built
  locally.
- [x] **Answered** (2026-12-03):
  - Customer deductions: GST TDS (section 51) only. No TDS 194C, no
    retention.
  - First bank statement CSV: HDFC.
  - Server: the office PC, behind Cloudflare Tunnel.

## Leftovers from Phase 0 / 1

- [ ] **Move the self-hosted stack to production:** follow
  `docs/deployment/self-host.md` § First setup. Set `DEPLOY_ENABLED=true`
  and the deploy secrets. After a week of traffic, remove `render.yaml` and
  `render-deploy.yml`.
- [x] **Verify JWTs at the edge.** Done: set `JWT_PRIVATE_KEY` (backend) and
  `JWT_PUBLIC_KEY` (Vercel) per `docs/security/jwt-keys.md`. Original note: `apps/web/src/proxy.ts` only checks that
  the tokens exist. Move Django to RS256 signing and verify the signature and
  `exp` at the edge with `jose` and the public key. Never share the HS256
  secret with Vercel.
- [x] **Clear the audit exceptions and warnings.** Done except 3 advisories
  that no Expo release fixes yet (`image-size` x2, `decode-uri-component`,
  dev tooling only); they stay in `ignoreGhsas`. Original note:
  - 5 high advisories sit in `ignoreGhsas`: Expo `image-size` in
    `apps/mobile`, zod, `decode-uri-component`, and the dev-only vite one.
    Upgrade until each entry can be removed.
  - Fix the 6 ESLint warnings, then make CI fail on warnings.
  - Fix the Django 2028 deprecation and the naive `DateTimeField` warnings in
    `modules/hr/backend/tests/test_people_ops.py`.
- [x] **Load tags in one query.** Done. Original note: The purchase bill list still loads tags
  bill by bill (`serializers/purchase_bill.py`, `get_tags`); it needs a
  batch lookup from `tagging`. The timeline's bill lookups
  (`apps/web/src/lib/audit.ts`) also need one batch endpoint.
- [x] **Plan items 0.2 and 0.5:**
  - 0.2: `shared.middleware.get_client_ip` and `shared.throttles` read `CF-Connecting-IP` behind the tunnel (`TRUST_CF_CONNECTING_IP=1` in `compose.prod.yml`), set DRF `NUM_PROXIES=TRUSTED_PROXY_COUNT`, and tests verify forged `X-Forwarded-For` doesn't change the throttle key (`platform/tests/test_client_ip_throttling.py`).
  - 0.5: Face-AI uploads capped at 5 MB (`MAX_UPLOAD_BYTES` in `services/face-ai`).
- [x] **Plan item 0.14:** added `.github/dependabot.yml`.
- [x] **The header "Live" indicator** was removed from `apps/web/src/components/app-header.tsx` (replaced by `LiveRefresh`).

## Phase 2: accounting core (the largest piece)

1. **Platform groundwork.** Done on branch `feat/phase-2-groundwork`
   (ADR-0003). Run migrations `sequences 0001` and `finance 0005` in
   production.
   - Add `critical=True` event subscribers to `platform/shared/events.py`:
     they run inside the caller's transaction and pass errors up instead of
     swallowing them.
   - Move financial `publish` calls inside their atomic blocks.
   - Create a `platform/sequences` capability: move finance's locked
     numbering there, and use it for DC auto-numbering.
   - Write an ADR for both.
2. **Ledger models** in `modules/finance/backend/ledger/`. Done on branch
   `feat/phase-2-ledger`; run migration `finance 0006` in production.
   - `Account`, `JournalEntry` and `JournalLine`.
   - Debits must equal credits.
   - Corrections are reversal entries, never edits.
   - Every posting checks that its period is open.
   - Seed a chart of accounts for an Indian contractor.
3. **Automatic postings** as critical subscribers. Done on branch
   `feat/phase-2-postings`; rules in `modules/finance/backend/ledger/postings.py`.
   - Invoices: generate and import post; a correction reverses and reposts
     only when figures or date change; cancel and delete reverse.
   - Purchase bills: new `purchase.bill.confirmed` event, published on
     approval (manual or automatic) and on mark-paid. Correction reposts,
     reject and delete reverse. New `itc_eligible` field (default true):
     input GST is claimed only when eligible and the CGST/SGST/IGST split is
     stated; otherwise the tax is booked as purchase cost.
   - A document whose month is locked is booked today, with a note in the
     narration.
   - Not yet run in production. When ready:
     1. migrate (`purchase 0011` adds `itc_eligible`);
     2. `python manage.py ledger_backfill_invoices --dry-run`, then without
        `--dry-run`;
     3. `python manage.py purchase_ledger_backfill --dry-run`, then without.
   - Payments (mark paid) post nothing yet: that is step 4.
4. **Receipts and payments.**
   - Allocations and deductions: GST TDS (section 51) only.
   - Partial payment status.
   - Credit and debit notes.
   - Replace one-click mark-paid with "record full payment".
5. **Bank reconciliation:** HDFC CSV import first, automatic matching, a manual match
   screen.
6. **Reports:** trial balance, profit and loss, balance sheet, account
   ledgers, aging, cash flow.
7. **`ledger_reconcile` daily cron:** raises an alert on any mismatch. Add it
   to `infrastructure/docker/crontab`.

## Later phases (unchanged)

| Phase | Scope |
| --- | --- |
| 3 | Purchase orders, delivery confirmation, bill lines, three-way match, duplicate block, vendor fields |
| 4 | GSTR-1 JSON, GSTR-3B from the ledger, e-way bill capability |
| 5 | Month-end close checklist, ledger-fed executive dashboard |
| 6 | Design Bible cleanup and guard, `lib/format.ts`, Zod forms, accessibility, mobile, new navigation |
| 7 | CI hardening, more Playwright flows (signed-in, needs a test backend), route-handler and server-action tests, coverage, CODEOWNERS and branch protection. Done: Playwright smoke suite (`apps/web/e2e`), Hypothesis ledger properties, telegram-bot and face-ai suites in CI |

## Known bugs

- **Correcting an invoice a second time fails** with `UNIQUE constraint
  failed: storage_file.key`: the regenerated workbook/PDF reuses the storage
  key of the soft-deleted previous revision. Found 2026-12-06; pre-dates the
  ledger work.
- `ruff check .` and `ruff format --check .` fail on `main` (13 findings, 14
  files), mostly from commit `5df3b5d`.

## Working notes

- Tests: `cd platform && .venv/bin/pytest -c pytest.ini --rootdir=. -p no:cacheprovider <paths>`.
  Don't add `-q`: `pytest.ini` already sets it, and `-qq` hides the summary.
- zsh doesn't word-split `$VAR` commands; wrap `git -c ...` in a function.
- Don't `git stash` while another session is editing this tree.
