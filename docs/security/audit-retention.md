# Audit Log Retention, Archiving, and Immutability Policy

## Retention Horizon (India Statutory Minimum)
Under the Companies (Accounts) Rules / Income Tax Act / GST Act, books of account and supporting transaction records must be retained for **at least 8 financial years** following the end of the relevant financial year.

Accordingly:
1. **`audit_log` rows are never deleted** (`AuditLog.delete()` and `AuditLog.hard_delete()` raise `ValueError`, and PostgreSQL enforces a `BEFORE UPDATE OR DELETE` trigger blocking deletes and any non-archive updates).
2. **Archiving vs. deletion**: after active operational review windows, older records may be marked `archived = True` via `AuditLog.archive()`, which leaves all business content, timestamps, `prev_hash`, `entry_hash`, and `chain_seq` intact.
3. **Cold archival / compliance exports**: export filtered date ranges via **Reports -> Audit trail** (`GET /api/v1/audit/export/?export_format=csv|xlsx`) for external WORM storage / statutory audit packs.

## Tamper-Evidence Verification
- Every `AuditService.record()` write acquires a `select_for_update()` lock on `AuditChainHead` per tenant inside `transaction.atomic()` and stores `prev_hash`, monotonic `chain_seq`, and `entry_hash = sha256(prev_hash + canonical_json(entry))`.
- Schedule `python manage.py audit_verify_chain --alert` weekly via external cron alongside `alerts_check_due`. Any mismatch raises an urgent owner alert.
