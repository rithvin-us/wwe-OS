# Plan for improvement: five priorities

Status: **Proposed** · Written 2026-12-04 · Owner: operator
Scope: the five priorities from the external review ("Suggested priorities"):
audit logging, automated testing, measurable business impact, proper
authorization, and one intelligent workflow that works end to end.

This plan is built from what is in the repository today, not from scratch.
Each section starts with **what already exists**, then the **gaps**, then
**execution steps** with acceptance criteria. Everything respects
`CLAUDE.md`: business logic in `modules/`, capabilities in `platform/`, no
module imports another module, UI follows `docs/design/design-bible.md`, and
the product stays single-operator (no access-gating UI unless asked).

---

## 0. Summary

| # | Priority | Already in the project? | Biggest gap |
|---|---|---|---|
| 1 | Audit logging | **Partly.** An append-only `AuditLog` and `AuditService` exist, HR records its actions, other modules audit through event subscribers, and the Business Timeline reads the log. | Most entries do not show *what changed* (no before/after values). Purchase entries carry no change data at all. Sensitive HR values (salary, bank account) can be copied into the log in plain text. |
| 2 | Automated testing | **Largely.** 51 platform test files, 51 module test files, 13 web Vitest files, a 5-test Playwright smoke suite, all run in CI. | No signed-in end-to-end test of a real business workflow. No coverage measured or enforced. No test that every API is permission-guarded. |
| 3 | Measurable business impact | **No.** Only HTTP request counters (`platform/shared/metrics.py`). | Nothing measures time saved, automatic vs. manual handling, or correction rates. |
| 4 | Proper authorization | **Backend built, dormant by design.** RBAC (`permissions`, `roles`, `HasPlatformPermission`), tenancy, and JWT auth exist. Most module views declare `required_permissions`. | Permission checks pass when a view declares no permission (fail-open). A few views only check sign-in. Sensitive personal data is stored in plain text and returned unmasked. |
| 5 | One intelligent workflow | **Mostly.** Invoice import (extract → review → commit, confidence, content-hash dedupe) and purchase bill OCR via Telegram (duplicate flag, Needs-attention review) both work through `platform/ai`. | No approval step for purchase bills or imported invoices (only HR registers approval sources). No end-to-end test and no measured outcome for the flow. |

**Recommended order:** 4 (fail-closed and data protection, small and urgent)
→ 1 (audit diffs, these depend on the redaction rules from 4) → 5 (the
flagship workflow) → 3 (measure the workflow from 5) → 2 (runs alongside every
phase and is finished last with coverage gates).

---

## 1. Audit logging

### 1.1 What exists

- `platform/audit/models.py`: `AuditLog` is tenant-scoped and records actor,
  action, module, object type and id, IP, user agent, and `changes` (JSON).
  It is immutable: `save()` refuses content updates, and `delete()` and
  `hard_delete()` raise. Archiving is the only allowed change.
- `platform/audit/services.py`: `AuditService.record()` reads actor, tenant,
  IP and user agent from request context and publishes `AUDIT_RECORDED`.
  Platform events (user, role, permission, tenant) are subscribed.
- HR services call `AuditService` directly: employee, attendance, leave,
  payroll, expense, onboarding, enrollment, registers, HRMS upload.
- Purchase, documents, assets and contracts record through
  `events/subscribers.py`. Finance invoices record in `services/invoice.py`.
- API: `GET /api/v1/audit/` with filters by module, action, actor, object
  and date (`audit.view`), plus archive (`audit.archive`).
- Web: `/timeline` (Business Timeline) reads `lib/audit.ts`. The
  `admin/audit` screen is commented out in `navigation.ts`.

### 1.2 Gaps

1. **No before/after.** `EmployeeService.update` stores `changes=dict(data)`,
   which holds only the new values. The purchase subscriber passes no
   `changes` at all, so "bill edited" does not say which field changed or
   from what to what.
2. **Sensitive values in the log.** `dict(data)` on an employee update can
   include `salary`, `bank_account`, `uan` and similar fields in plain text,
   inside a log that can never be deleted. This is the most urgent gap,
   because an immutable log cannot be cleaned up afterwards.
3. **Uneven coverage.** No test asserts that every state-changing service
   method writes an audit entry, so a new endpoint can skip it silently.
4. **No tamper evidence.** Immutability is enforced in the ORM but not in
   the database. A raw SQL `UPDATE` would go unnoticed.
5. **Not easy to read per record.** The API can filter by object, but no
   bill, invoice or employee page shows a "History" panel.
6. **No export or retention policy** for statutory or auditor requests.

### 1.3 Execution steps

**A1. Structured diff helper (platform).**
- Add `audit/diff.py` with `snapshot(instance, fields)` and
  `diff(before, after) -> {"field": {"from": x, "to": y}}`. Serialize
  Decimal, date and FK values to strings.
- Extend `AuditService.record()` with optional `before=` and `after=`
  arguments. When both are given, compute `changes` with `diff()`. Keep the
  current `changes=` argument for compatibility.
- Accept: unit tests for scalar, Decimal, date, FK and None values; an
  unchanged field never appears in the diff.

**A2. Redaction (platform, done before A3).**
- Add an `AUDIT_REDACTED_FIELDS` registry. Modules register their sensitive
  field names through their `apps.py` `ready()` hook, the same pattern as
  permissions: HR registers `salary`, `bank_account`, `ifsc`, `uan`,
  `pf_number`, `esi_number`, `pan`, `aadhaar`, and the face-embedding
  fields.
- `diff()` writes `{"from": "•••", "to": "•••", "redacted": true}` for these
  fields. The entry still shows *that* salary changed, never the values.
- Add a one-off management command, `audit_scan_sensitive`, that reports
  (and does not change) existing rows holding registered sensitive keys, so
  the operator knows the exposure. Archiving them is the operator's decision.
- Accept: a test that updates an employee's salary and bank account and
  asserts the stored `changes` holds no raw value.

**A3. Adopt diffs at the call sites.**
- HR: `employee.update`, `offboard`, payroll finalize, leave decide,
  attendance correct. Take a snapshot before the change and pass
  `before`/`after`.
- Purchase: `update_bill`, `mark_paid`, `unmark_paid`, `delete_bill`. Pass a
  `changes` payload in the published event, and have the subscriber forward
  it. Purchase stays decoupled because it publishes; audit subscribes.
- Finance: invoice update, cancel, and import commit (the import commit
  records which extracted values the operator corrected before committing,
  which also feeds §3).
- Accept: each listed action produces an entry whose `changes` names the
  edited fields with from/to values.

**A4. Coverage guard test.**
- Add `platform/tests/test_audit_coverage.py`. It drives each module's write
  endpoints (create, update, delete, decide) through the API client and
  asserts that one `AuditLog` row with the expected `action` was added.
  Keep a table of endpoints and expected actions in the test so new endpoints
  have to be added to it.

**A5. Tamper evidence.**
- Add `prev_hash` and `entry_hash` columns, where
  `entry_hash = sha256(prev_hash + canonical_json(row))`, chained per tenant
  and written inside the same transaction as the row.
- Add a `audit_verify_chain` management command and a weekly
  `deadlines`/`alerts` job that raises an operator alert if the chain breaks.
- On PostgreSQL, add a migration with a trigger that rejects `UPDATE` (except
  `archived`/`updated_at`) and `DELETE` on `audit_log`. Skip it on sqlite for
  tests.

**A6. Per-record History (web).**
- Add a shared `RecordHistory` component in `@bop/ui` (one component, not a
  copy per module). It calls `/api/v1/audit/?object_type=&object_id=` and
  shows a plain-language list: "Rithvin changed Amount from ₹12,000 to
  ₹12,500 · 4 Dec, 11:02". Redacted fields read "Salary was updated".
- Mount it as a tab in the bill details dialog, the invoice detail page and
  the employee profile. Follow the design bible; tokens only.
- Accept: mobile-first layout checked at 360 px; empty state is
  "No changes recorded yet".

**A7. Export and retention.**
- Add CSV/XLSX export of a filtered audit query through `platform/reporting`
  (do not build a separate exporter).
- Document the retention policy in `docs/security/`: keep for at least
  8 years for statutory records, archive (never delete) after that.

**Estimate:** about 4–6 days. A1–A3 are the core and A5–A7 can follow.

---

## 2. Automated testing

### 2.1 What exists

- Backend: about 51 test files in `platform/tests` and about 51 under
  `modules/*/backend/tests` (finance 20, HR 16, purchase 6, documents 5,
  assets 2). The legacy HR payroll and shift suites run against the copied
  engines.
- Services: `telegram-bot` (4) and `face-ai` (2) test files.
- Web: 13 Vitest files under `apps/web/src`.
- E2E: `apps/web/e2e/smoke.spec.ts` (Playwright) covers the login page, the
  public privacy page, redirects for signed-out visitors, and refusal of
  forged cookies. CI runs it.
- CI (`.github/workflows/ci.yml`): Biome, Next lint, build, tsc, Vitest,
  Playwright, ruff, `manage.py check`, pytest, and service tests, plus
  CodeQL, dependency review and gitleaks.

### 2.2 Gaps

1. E2E covers only signed-out behaviour. No test signs in and completes a
   business task.
2. Coverage is not measured, so nobody can see untested areas or stop
   coverage from dropping.
3. No test checks that every API view has an explicit permission (see §4).
4. Thin modules: assets (2), contracts and inventory (few or none).
5. No contract test between web `lib/*.ts` fetchers and the DRF
   serializers, so a renamed field breaks the UI silently.
6. Mobile (Capacitor or Expo) has no automated check beyond the Android
   build.

### 2.3 Execution steps

**T1. Authenticated E2E harness.**
- Add a CI job that starts Django (sqlite, `settings_test`, a seeded
  tenant and Owner via a `seed_e2e` management command) and `next start`.
- Add a Playwright `global-setup.ts` that signs in once through the real
  login form and saves `storageState`.
- Accept: the job is green in CI in under 8 minutes.

**T2. Critical-workflow E2E specs** (one file each, using fixture files under
`apps/web/e2e/fixtures/`):
1. `invoice-import.spec.ts`: upload a sample invoice image → extraction
   (use a stubbed AI provider; see below) → correct one field → commit →
   the invoice appears in the register → History shows the correction.
2. `purchase-bill.spec.ts`: ingest through the service-token endpoint →
   bill shows "Needs attention" → fix it → mark paid → it leaves the
   pending list.
3. `leave-approval.spec.ts`: create a leave request → it appears in
   Approvals → approve it → the balance updates.
4. `payroll-run.spec.ts`: run payroll for a fixture month → totals match
   the golden values from the legacy suite.
5. `employee-lifecycle.spec.ts`: onboard → edit salary → offboard → the
   audit entries exist and salary is redacted.
- **AI stub:** add a `fake` provider to the routing table in
  `platform/ai/providers.py`, enabled only when `AI_PROVIDER=fake`, that
  returns fixture JSON keyed by file hash. No test ever calls Gemini.

**T3. Coverage reporting and gates.**
- Backend: add `pytest-cov`, publish `coverage.xml` as a CI artifact, and
  fail the build if total coverage drops below the current baseline minus
  1 point. Raise the floor every month.
- Web: enable `@vitest/coverage-v8` with the same ratchet rule.
- Accept: the baseline is recorded in `docs/reports/` on first run.

**T4. Permission-coverage test** (also used by §4): walk the URL resolver,
and for every DRF view assert that it is either in an explicit public
allowlist (health, login, face login, check-in, service-token ingest) or
declares `required_permissions` for every action.

**T5. API contract tests.**
- Generate the OpenAPI schema (`drf-spectacular`, already installed) in CI
  and type-check `apps/web/src/lib/*.ts` response types against it with
  `openapi-typescript`. A schema diff fails the build until the types are
  regenerated.

**T6. Fill thin modules.** Assets/delivery challans: numbering, PDF render,
and the state machine. Contracts: renewal deadlines. Each new service method
gets a unit test in the same PR from now on (add this to the PR template
checklist).

**T7. Mobile smoke test.** Run the Playwright smoke suite again with the
`Pixel 7` device profile against the web build used by Capacitor.

**Estimate:** about 6–8 days. T1–T2 are the most valuable, T3–T4 are about
1 day.

---

## 3. Measurable business impact

### 3.1 What exists

- `platform/shared/metrics.py` holds HTTP request counts and durations only.
- The data needed to measure impact already exists but is not collected:
  invoice import item status and confidence, purchase bill status
  (`PROCESSED` vs `NEEDS_ATTENTION`), duplicate flags, face check-ins,
  automatic payroll runs, and (after §1) the fields the operator corrected.

### 3.2 Goal

Answer, with real numbers and no invented figures: *"How much time and
manual effort did WWE OS save this month?"* Show the result on the Executive
Dashboard and in a monthly report.

### 3.3 Execution steps

**M1. Define the metrics** (write them in `docs/specs/impact-metrics.md`
first):

| Metric | Definition | Source |
|---|---|---|
| Documents processed | Count of purchase bills plus imported invoices plus emailed documents. | module events |
| Touchless rate | Share of documents committed with **no field corrected** by the operator. | audit diffs (§1 A3) |
| Correction rate per field | Which extracted fields get corrected most often. | audit diffs |
| Duplicates caught | Bills flagged `is_duplicate`; import items deduped by hash. | purchase, finance |
| Time to process | Median time from ingest to committed/processed. | event timestamps |
| Attendance captured automatically | Face check-ins as a share of all attendance marks. | HR attendance |
| Automated runs | Payroll runs, register generations, automation rules run. | events |
| **Estimated time saved** | Σ (count × baseline minutes per task) − actual operator handling time. | above + baseline |

**M2. Measure the baseline honestly.**
- Add an `ImpactBaseline` setting (per tenant, editable in Settings) for
  minutes per task done manually: entering a bill, entering an invoice,
  taking attendance, preparing payroll. Ship it **empty**. Until the
  operator enters a baseline, the dashboard shows "Set a baseline to see time
  saved", never a made-up number (the no-fake-data rule).
- Provide a short guide: time 10 manual entries of each type once, then
  enter the median.

**M3. Collect the metrics (platform capability).**
- Add a `platform/impact` app, the same kind of thing as `reporting`: an
  `ImpactEvent` table (tenant, kind, module, object ref, `started_at`,
  `finished_at`, `touchless: bool`, `corrections: int`).
- Modules publish the domain events they already emit, and `impact`
  subscribes. No module imports `impact`.
- Add a nightly roll-up into an `ImpactDaily` table so the dashboard reads a
  small table.

**M4. Show it.**
- Add an "Impact" KPI group to `apps/web/src/config/dashboard.ts` using the
  existing `live`/`error`/`unwired` contract: Time saved this month, Touchless
  rate, Duplicates caught, Median processing time.
- Add a monthly "Operations impact" report under Reports (PDF/XLSX through
  `platform/reporting`) with month-over-month trends from `@bop/charts`.
- Add one AI insight line on the dashboard through `AIService`, for example
  "Vendor GSTIN was corrected on 9 of 31 bills; consider adding ABC Traders
  to the vendor list." It is generated only from the roll-up numbers.

**M5. Prove it.** After 30 days of collection, write
`docs/reports/impact-report-YYYY-MM.md` with the measured numbers, the
baseline method, and the limitations.

**Estimate:** about 5–7 days of build, plus 30 days of collection before the
first credible report.

---

## 4. Proper authorization

> Product mode stays single-operator: **no new access-gating screens** unless
> asked. This work makes the backend correct and safe now, so that a second
> user can be added later by turning screens on, not by rewriting security.

### 4.1 What exists

- `platform/permissions` (registry, synced at `post_migrate`),
  `platform/roles` (the Owner role gets every permission, with inheritance),
  and `shared/permissions.HasPlatformPermission`.
- DRF default is `IsAuthenticated`. JWT cookie auth, refresh, and forged
  cookie refusal (tested in E2E). Service-token auth for ingestion
  (Telegram, email) with rate limits.
- Tenancy: `TenantOwnedModel`, tenant context middleware, and audit queries
  scoped by tenant.
- Most module views declare `required_permissions` (HR 22 of 24 views,
  finance 5 of 5, purchase 2 of 4, others 1 of 1).
- Users, Roles, Permissions and Audit screens are hidden on purpose.

### 4.2 Gaps

1. **Fail-open default.** `HasPlatformPermission.has_permission` returns
   `True` when a view sets no `required_permissions`, or when an action is
   not in the map and no `default` is given. A new action added to an
   existing viewset is therefore open to every signed-in user.
2. **Sign-in-only views:** `hr/api/people_ops_views.py` `PolicyChatView`
   checks sign-in only. The ingest views (`purchase` ×2, `documents` email)
   use service tokens, which is acceptable but should be listed explicitly.
3. **Sensitive data in plain text.** `Employee.salary`, `bank_account`,
   `uan`, `pf_number` (and similar) are stored unencrypted and returned in
   full by `hr/serializers/employee.py` to any user with HR read access.
4. **No object-level checks.** Row access relies only on tenant filtering.
   That is fine for one operator, but there is no hook for "own records only"
   (for example, an employee self-service view later).
5. **No tenant-isolation test across modules.** Isolation is tested in
   `test_tenancy.py` for the platform, but not for every module endpoint.

### 4.3 Execution steps

**Z1. Fail closed.** *(urgent, about 0.5 day)*
- Change `HasPlatformPermission`: if `required_permissions` is missing, or
  no code resolves for the action, **deny** (return `False`) and log a
  warning that names the view. Views that should be open to any signed-in
  user say so explicitly with `required_permissions = PUBLIC_TO_AUTHENTICATED`
  (a sentinel).
- Add the T4 permission-coverage test from §2 in the same PR.
- Give `PolicyChatView` the permission `hr.policy.read`, registered in HR's
  `permissions/registry.py`.
- Accept: the full pytest suite is green, Owner behaviour is unchanged (the
  Owner has every permission), and a new viewset action without a mapping
  returns 403 in a test.

**Z2. Sensitive-field protection.**
- Add a `platform/shared/crypto.py` field (`EncryptedCharField` and
  `EncryptedDecimalField`) using Fernet with a key from env
  (`FIELD_ENCRYPTION_KEY`, with rotation support through `MultiFernet`).
  Put it in `platform/` so modules do not each build their own.
- Migrate the HR sensitive fields with a data migration that encrypts
  existing rows. Payroll engines read decrypted values through the model
  unchanged, and the legacy suites must stay green. Do not touch engine
  arithmetic (`docs/specs/hr-migration.md` §3).
- Add the permission `hr.employee.view_sensitive`. The serializer returns
  masked values (`XXXX1234`) unless the user has it. The Owner has it, so
  the single-operator UI does not change.
- Add `FIELD_ENCRYPTION_KEY` to `render.yaml` and `docs/deployment/backend.md`,
  with key backup steps in `docs/security/`.

**Z3. Object-level hook.** Add an optional `has_object_permission` path to
`HasPlatformPermission` that calls a view's `object_scope(user, obj)` if the
view defines one. No view uses it yet. Document it in `docs/architecture/rbac.md`.

**Z4. Tenant-isolation test matrix.** A parametrized test creates two
tenants, writes a record in tenant A through each module's create endpoint,
and asserts that tenant B gets 404 on retrieve/update/delete and does not
see it in list results.

**Z5. Security headers and session hygiene review.** Check CSP, HSTS,
cookie flags (`HttpOnly`, `Secure`, `SameSite=Lax`), refresh-token rotation
and reuse detection, and login throttling. Record the results in
`docs/security/` and fix whatever is missing.

**Z6. ADR.** Write `docs/adr/0004-fail-closed-permissions-and-field-encryption.md`.

**Estimate:** about 4–5 days (Z1 half a day, Z2 two days, the rest
1.5 days).

---

## 5. One genuinely intelligent workflow: invoice and bill extraction to approval

### 5.1 Choice

Make **purchase bill intake** the flagship end-to-end flow, and reuse the
same review-and-approve pattern for **invoice import**. Purchase is already
the reference module, has the most real traffic (Telegram), and connects to
payments, which makes the time saved easy to measure (§3).

### 5.2 What exists

- Intake: Telegram bot → service-token `POST /purchase/bills/ingest/` →
  stored file → OCR through `platform/ai` (`purchase_ocr.py`) → vendor
  matched or created → duplicate check (`is_duplicate`) → status
  `PROCESSED` or `NEEDS_ATTENTION` → search index → operator notified.
  Emailed documents go through `documents/email_views.py`.
- Review: `bill-details-dialog.tsx` and `bills-table.tsx` show confidence,
  and `update_bill` corrects and re-processes a bill. Locked periods are
  respected (`_assert_period_open`).
- Payment: `mark_paid` and `unmark_paid`, and a reconciliation report.
- Invoice import: batch → queued items → extraction → `EXTRACTED` or
  `NEEDS_ATTENTION` → `import-review.tsx` → commit or discard,
  content-hash dedupe, GSTIN rules in `computation.py`.

### 5.3 Gaps for "end to end"

1. **No approval step.** Only HR registers `approvals` sources, so a bill
   goes from processed to paid with no "approved for payment" decision, and
   it does not appear in the cross-cutting Approvals cockpit.
2. **Verification is shallow.** Totals and tax maths, GSTIN checksum, PO
   or vendor history, and amount anomalies are not checked as one
   explainable list of reasons a bill needs attention.
3. **Source grounding.** The reviewer cannot see which part of the document
   each extracted value came from.
4. **No learning loop.** Corrections are not fed back (for example, vendor
   aliases and per-vendor field hints).
5. No E2E test (§2 T2) and no impact measurement (§3).

### 5.4 Execution steps

**W1. Verification engine (module-side, explainable).**
- Add `purchase/backend/services/verification.py`, which returns a list of
  `Check(code, passed, message, field)`:
  - line items × rate add up to the subtotal; subtotal + tax equals the total
    (±₹1 for rounding);
  - CGST+SGST vs IGST is consistent with the place of supply;
  - GSTIN format and checksum (reuse the `platform/rules` validators; add
    the checksum there if it is missing, not in the module);
  - duplicate: same vendor + bill number, or the same content hash;
  - anomaly: amount more than 3× the vendor's 6-month median, or a new
    vendor with an amount above a threshold (a `platform/rules` setting);
  - extraction confidence of a key field below the threshold.
- Store the results on the bill (`verification` JSON). `NEEDS_ATTENTION` is
  set only by failed checks, with a plain-language reason for each.
- Accept: unit tests per check, and the bill dialog shows the failing
  reasons as a list.

**W2. Approval for payment.**
- Purchase registers an `ApprovalSource` (as `hr/backend/approvals.py`
  does): kind `purchase.bill`, `pending()` = bills that are `PROCESSED`,
  unpaid, and not yet approved, `decide()` = approve or reject with a note.
- Add `approval_status` and `approved_by`/`approved_at` to `PurchaseBill`.
  `mark_paid` requires approval (configurable, default on).
- **Automatic approval:** bills that pass every check, come from a known
  vendor, and are under a set amount (a `platform/rules` setting, default
  off) are approved automatically with actor "Automatic", and this is
  audited. This follows the "automation first; operator handles exceptions"
  rule.
- Publish `purchase.bill.approved` and `purchase.bill.rejected`; audit (§1)
  and impact (§3) subscribe.
- Apply the same pattern to invoice import items: an approval source for
  imported invoices whose values were not corrected and pass the checks.

**W3. Source-grounded review UI.**
- Ask the extractor (prompt in `purchase_ocr.py`, through `AIService`) to
  return a bounding box or page region for each key field, and store it with
  the extraction.
- In the bill dialog, show the document beside the fields. Selecting a field
  highlights its region. Low-confidence fields are marked with a token colour
  (design bible), and failed checks appear in line with the field.
- On mobile, show the document above the fields with a "Show on document"
  toggle per field.

**W4. Learning loop.**
- On each correction (from audit diffs), update a per-tenant
  `VendorProfile` hint: alias names, usual GST type, usual line-item
  layout. Pass the hints into the extraction prompt for the next bill from
  that vendor.
- Track the correction rate per vendor in §3. It should fall over time, and
  that is the proof the workflow is learning.

**W5. Close the loop to payment.**
- Approved, unpaid bills appear in Deadlines by due date. `mark_paid`
  records the payment reference. The reconciliation report gains an
  "Approved, awaiting payment" section.

**W6. Tests and proof.** Write the `purchase-bill.spec.ts` and
`invoice-import.spec.ts` E2E specs (§2 T2) using the fake AI provider, plus
golden fixtures: 10 real-shaped bills with expected extraction and check
results. Run them in CI.

**Definition of done for the workflow:** a bill sent on Telegram is
extracted, checked, (automatically) approved or put in Approvals with
reasons, paid, reconciled and audited, with each step visible in the bill's
History and counted on the Impact dashboard. The operator only touches
exceptions.

**Estimate:** about 8–10 days.

---

## 6. Phased schedule

| Phase | Weeks | Work | Exit gate |
|---|---|---|---|
| **P1 Safety** | 1 | Z1 fail-closed + T4 permission test; A2 redaction + `audit_scan_sensitive`; Z6 ADR | pytest green; no open view without an allowlist entry; salary never stored raw in audit |
| **P2 Data protection and audit** | 2 | Z2 field encryption; A1 diff helper; A3 call sites; A4 coverage test; Z4 tenant matrix | legacy HR suites unchanged and green; every listed write action leaves an entry with a diff |
| **P3 Flagship workflow** | 3–4 | W1 verification, W2 approvals, W3 grounded review, W5 payment loop; T1 E2E harness + AI fake provider | purchase and invoice E2E specs green in CI |
| **P4 Impact** | 5 | M1–M4 impact capability, baseline settings, dashboard KPIs, monthly report; W4 learning loop | dashboard shows `live` impact KPIs, or an honest "set a baseline" state |
| **P5 Hardening** | 6 | A5 hash chain + Postgres trigger; A6 History panel; A7 export; T3 coverage ratchet; T5 contract tests; T6 thin modules; T7 mobile smoke; Z3, Z5 | coverage baseline recorded; all CI gates green |
| **P6 Proof** | +30 days | M5 first impact report | `docs/reports/impact-report-YYYY-MM.md` published with measured numbers |

Total build: about 6 weeks for one developer, plus 30 days of data collection.

## 7. Verification for every phase

Before a phase is "done", run and paste the real output of the CI gates from
`CLAUDE.md`: `pnpm exec biome ci .`, `pnpm --filter web lint`,
`pnpm --filter web build`, `pnpm exec tsc --noEmit -p apps/web/tsconfig.json`,
`pnpm --filter web test`, `pnpm --filter web e2e`, `python -m ruff check .`,
`python -m ruff format --check .`, `cd platform && python manage.py check && pytest`.

## 8. Risks

| Risk | Mitigation |
|---|---|
| Encrypting HR fields breaks the payroll engines | Decryption is transparent at the model layer; the legacy suites must pass unchanged before merge; ship the migration behind a backup (`platform/backups`). |
| Fail-closed blocks an endpoint the operator uses | The Owner has every permission, so only views with *no* declaration are affected, and the T4 test lists them before the switch. |
| Lost encryption key means lost data | `MultiFernet` rotation, key stored in the Render secret plus an offline backup, and a restore drill documented in `docs/security/`. |
| Impact numbers look invented | No baseline means no "time saved" figure; the method is shown in the report; raw counts are always shown beside estimates. |
| AI costs or flakiness in tests | The fake provider in CI; no real provider calls in any test. |
| Hash chain conflicts under concurrency | Compute the chain inside the same transaction with `select_for_update` on a per-tenant chain-head row. |
