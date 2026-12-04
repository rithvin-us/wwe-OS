# Authorization Architecture (Fail-Closed RBAC & Object Scope)

## Principles
1. **Default-Deny (`HasPlatformPermission`)**: Every authenticated DRF view and viewset enforces `HasPlatformPermission`. Any view missing `required_permissions`, or any action/HTTP method missing from the permission map, returns `403 Forbidden` and logs a warning naming the view.
2. **Explicit Authenticated Public Routes**: Endpoints intended for any signed-in user (such as `/api/v1/auth/me/`, `/api/v1/notifications/`, `/api/v1/approvals/`, `/api/v1/briefing/today/`) must declare `required_permissions = PUBLIC_TO_AUTHENTICATED` (either for the whole view or per action).
3. **CI Coverage Gate**: `platform/tests/test_permission_coverage.py` walks the entire Django URL resolver and fails CI if any view is neither in `PUBLIC_OR_SERVICE_VIEWS` nor gated by `HasPlatformPermission` with registered `Permission` codes for every active action and method.
4. **Tenant Isolation**: Every queryset filters by `request.user.tenant_id` (enforced across all modules by `platform/tests/test_tenant_isolation_matrix.py`).
5. **Object-Level Scope Hook (`object_scope`)**: Views requiring per-record authorization (beyond tenant isolation + role permission) implement `def object_scope(self, user, obj) -> bool:`, which `HasPlatformPermission.has_object_permission()` invokes automatically whenever `get_object()` resolves an instance. Superusers bypass both role and object checks.
6. **Field Masking**: Sensitive employee compensation/KYC fields (`salary`, `pf_number`, `uan`, `esic_number`, `bank_account`, `ifsc_code`) are encrypted at rest with `MultiFernet` and masked in API serialization unless the caller holds `hr.employee.view_sensitive`.
