# ADR-0004: Fail-closed permissions and field-level encryption

- **Status:** Accepted
- **Date:** 2026-12-04
- **Deciders:** Engineering / Operator

## Context

WWE OS runs in single-operator mode today, with the RBAC and multi-tenancy
kernel kept intact so additional staff can be added without rewriting security.
An audit of the platform surfaced two latent security risks:

1. `HasPlatformPermission.has_permission()` defaulted to returning `True` when a
   view omitted `required_permissions` or did not map the current action/method.
   Any new endpoint or action added without a permission mapping was therefore
   implicitly open to any authenticated user.
2. Sensitive HR personal and statutory fields (`salary`, `bank_account`,
   `ifsc_code`, `uan`, `pf_number`, `esic_number`, `face_embedding`) were stored
   in plain text in the database, returned unmasked to any user with
   `hr.employee.read`, and copied in plain text into the immutable `AuditLog`.

## Decision

1. **Fail-closed `HasPlatformPermission`:**
   - If `required_permissions` is absent or no code resolves for the current
     `action` or HTTP `method`, `HasPlatformPermission.has_permission()` logs a
     warning naming the view and returns `False`.
   - Views intentionally open to any signed-in user declare
     `required_permissions = PUBLIC_TO_AUTHENTICATED` explicitly (at the view
     or action level, e.g. self-service profile, cockpit aggregators, and
     recipient-scoped notifications).
   - A CI test (`platform/tests/test_permission_coverage.py`) walks the entire
     Django URL resolver and verifies every route is either on the explicit
     public/service-token allowlist or declares `required_permissions` for
     every active action and HTTP method using valid registered permission codes.

2. **Audit redaction before diffs:**
   - `platform/audit/redaction.py` maintains `AUDIT_REDACTED_FIELDS`, populated
     by modules in their `apps.py` `ready()` hook (HR registers salary, bank,
     statutory ID, and face-embedding fields).
   - `AuditService.record()` and `audit.diff.diff()` replace values for
     registered keys with `{"from": "•••", "to": "•••", "redacted": true}`, so
     the trail records *that* a sensitive field changed without ever persisting
     raw values.

3. **Transparent field encryption and read masking:**
   - `platform/shared/crypto.py` provides `EncryptedCharField`,
     `EncryptedTextField`, and `EncryptedFloatField` / `EncryptedDecimalField`
     backed by `cryptography.fernet.MultiFernet` with key rotation via
     `FIELD_ENCRYPTION_KEY` (comma-separated Fernet keys; first key encrypts,
     all keys decrypt).
   - Model code, serializers, and the migrated HR payroll/shift engines read and
     write decrypted Python values transparently without changing arithmetic.
   - `hr.employee.view_sensitive` gates plain-text serialization of sensitive HR
     fields; users without it (while Owner retains all permissions) receive
     masked values (`XXXX1234`).

## Consequences

- New endpoints or ViewSet actions without `required_permissions` fail closed
  with HTTP 403 at runtime and fail CI in `test_permission_coverage.py`.
- Immutable `AuditLog` entries never capture raw salaries, bank accounts, or
  statutory identifiers. Existing historical rows are surfaced by the read-only
  `audit_scan_sensitive` command for operator review/archiving.
- Production deployments must back up `FIELD_ENCRYPTION_KEY` alongside database
  backups; key loss makes encrypted columns unreadable. Key rotation is
  zero-downtime by prepending the new key to `FIELD_ENCRYPTION_KEY`.
- Encrypted columns are not directly SQL-searchable or sortable by plaintext;
  lookup fields (`employee_code`, `tenant_id`, `status`) remain unencrypted.

## Alternatives considered

- **Keep fail-open with a linter rule:** Rejected because runtime safety
  should not depend solely on static checks, and DRF ViewSet custom `@action`
  methods are easy to add without touching `required_permissions`.
- **PostgreSQL `pgcrypto` column encryption:** Rejected to keep tests
  compatible with SQLite, support key rotation via `MultiFernet` in Python, and
  keep key material out of database query logs.
