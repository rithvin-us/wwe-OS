# Test Coverage Baseline & CI Ratchet Policy (T3)

## Gates Enforced in `.github/workflows/ci.yml`
- **Backend (`platform/`)**: `pytest --cov=. --cov-report=term-missing --cov-fail-under=60` (configured via `platform/.coveragerc`, outputs `coverage.xml` artifact on CI runs). Target ratchet progression: 60% -> 70% -> 80%.
- **Frontend (`apps/web/`)**: `vitest run` in CI (`@vitest/coverage-v8` ready once locked in `pnpm-lock.yaml`).
- **OpenAPI Schema Contract (T5)**: `python manage.py spectacular --validate --file /tmp/openapi.yaml` diffed cleanly against `docs/api/openapi.yaml`.
- **Authenticated E2E (T2 + T7)**: Playwright runs `smoke.spec.ts` against `desktop` + `mobile` (`Pixel 7` viewport overflow check) and `e2e/workflows/*.spec.ts` against a seeded Django (`seed_e2e`) + `AI_PROVIDER=fake` + Next.js stack.
