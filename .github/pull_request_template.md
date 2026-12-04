## Summary
- What changed and why:

## Verification Checklist
- [ ] Every new backend service method / API action has automated unit tests covering success, validation, and permission/tenant boundaries.
- [ ] Every new or modified DRF view/viewset declares `required_permissions` (or `PUBLIC_TO_AUTHENTICATED`) and passes `tests/test_permission_coverage.py`.
- [ ] Every new state mutation writes a structured diff via `AuditService.record(..., before=, after=)` (registered in `tests/test_audit_coverage.py`) and redacts sensitive fields.
- [ ] UI changes use design-system tokens, `@bop/ui` / `@bop/icons` / `@bop/charts`, and were checked at mobile (`390x844`) + desktop viewports.
- [ ] OpenAPI schema and frontend TypeScript contracts are in sync (`pnpm --filter web exec tsc --noEmit`).
