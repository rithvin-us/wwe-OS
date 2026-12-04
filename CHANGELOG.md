# Changelog

## v0.75.0 — 2026-12-04

Release checkpoint: the platform is roughly 75% complete.

### Live

- Backend on Render (`wwe-os-backend`), PostgreSQL on Supabase, web app on
  Vercel.
- Apps: HR, Purchases, Invoices, Documents, Delivery Challans, Reports,
  Business Timeline. Rithu AI co-pilot and Face-AI check-in.

### Fixed in this release

- `/healthz` and `/readyz` answer `HEAD`, so uptime monitors no longer report
  the backend as down (45e7468).
- Migrations now run at gunicorn start on Render. Production had fallen seven
  migrations behind, and HR returned 500 on a missing
  `hr_employee.permanent_address` column (598eb97).

### Verified

- Biome, Next.js ESLint, `tsc --noEmit`, `pnpm --filter web build`: pass.
- Vitest: 81 tests pass. Platform pytest: 974 pass, 1 skipped.
- Face-AI service tests: 19 pass. Telegram bot tests: 19 pass.
- Ruff check and format, `manage.py check`: clean.
- GitHub CI on 598eb97: pass.

### Known issues

- The Cloudflare tunnel behind `ai.water-works.in` and `bot.water-works.in`
  was deleted on the Cloudflare side (`Tunnel not found`), so Face-AI
  enrollment and check-in from the live site fail with 530 until the tunnel
  is recreated.
- The "Deploy (Render)" GitHub workflow fails because the `RENDER_API_KEY`
  Actions secret is not set. Render's own auto-deploy works.
- 6 open Dependabot alerts (1 high, 5 moderate).
