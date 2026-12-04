# Operations Impact Metrics Specification (M1)

Status: **Active** · Written 2026-12-04

This specification defines how WWE OS measures real operational impact with no
fabricated figures. Every metric is derived from persisted domain events,
audit diffs, and optional tenant-supplied manual baselines (`ImpactBaseline`).

## 1. Metric definitions

| Metric | Definition | Source |
|---|---|---|
| **Documents processed** | Total count of digitized purchase bills, committed imported invoices, and ingested email documents in the window. | `ImpactEvent` (`purchase.bill.*`, `finance.invoice_imported`, `documents.email_ingested`) |
| **Touchless rate** | Percentage of processed documents committed or approved with **zero operator field corrections** (`corrections == 0`). Shown as `—` when zero documents have been processed. | `ImpactEvent.touchless` driven by `audit.diff` correction counts |
| **Correction rate per field** | Per-field share of documents where the operator edited an extracted field (`seller_name`, `gst_number`, `total_rate`, `invoice_number`, etc.). Used to identify recurring OCR gaps and feed vendor learning hints (`VendorProfile`). | `ImpactEvent.corrected_fields` |
| **Duplicates caught** | Count of purchase bills flagged `is_duplicate=True` plus invoice import items deduplicated by content hash. | `purchase` duplicate flag, `finance` content-hash dedupe |
| **Time to process** | Median elapsed seconds from document ingest (`started_at`) to processed/committed (`finished_at`). | `ImpactEvent.started_at` -> `finished_at` |
| **Attendance captured automatically** | Face-AI biometric check-ins as a percentage of total attendance marks in the window. | HR `attendance` punch & grid events |
| **Automated runs** | Count of completed automated workflows: payroll runs, statutory register generations, and scheduled automation rule executions. | `hr.payroll.generated`, `hr.register.generated`, `automation.run` |
| **Estimated time saved** | `Σ (task_count × baseline_minutes) − actual_handling_minutes`. Computed **only** when the operator has configured `ImpactBaseline` for that task type; otherwise reported as `null` ("Set a baseline to see time saved"). | `ImpactDaily` + `ImpactBaseline` |

## 2. Honest baseline policy (M2)

`ImpactBaseline` ships completely empty (`null` for every task type).
WWE OS never invents default "minutes saved" numbers. To calibrate:

1. Time 10 manual entries of each task (entering a purchase bill, entering a
   sales invoice, taking daily attendance, preparing monthly payroll).
2. Enter the median minutes in **Settings → Operations impact baseline**.
3. The Executive Dashboard and monthly Operations Impact report show both the
   raw counts and the baseline-backed time saved estimate side by side.
