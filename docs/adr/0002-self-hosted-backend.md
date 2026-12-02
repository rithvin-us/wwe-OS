# ADR-0002: Self-host the backend with Docker Compose behind Cloudflare Tunnel

- **Status:** Accepted
- **Date:** 2026-12-03
- **Deciders:** Operator (owner), with Claude Code

## Context

The backend ran on Render's free plan: a web service, a Telegram worker and a
scheduler worker. Problems:

- Render's build can't reach the database, so migrations are run by hand.
- There's no Redis. Login lockout and rate limits are kept per process, which
  forced a single Gunicorn worker.
- Four scheduled jobs (automations, alerts, contract expiry, backups) had no
  schedule at all.
- Face-AI ran on an office PC behind a tunnel, with no fallback when it was
  down.
- Files defaulted to local disk, which the separate worker processes can't
  share.

## Decision

Run the backend stack on one machine (a VPS by preference) with
`infrastructure/docker/compose.prod.yml`:

| Service | Purpose |
| --- | --- |
| backend | API |
| scheduler | `pipeline_tick` plus a supercronic crontab |
| telegram-bot | Bill ingestion |
| face-ai | Face recognition for attendance and login |
| redis | Shared cache, lockout and rate-limit state |
| cloudflared | Cloudflare Tunnel |

Data stays where it is:

- **Database:** managed PostgreSQL (Supabase), unchanged.
- **Files:** Cloudflare R2.
- **Backups:** nightly `pg_dump` to a separate R2 bucket.

The web app stays on Vercel.

`deploy.yml` builds the images into GHCR after CI passes on `main`. Once
`DEPLOY_ENABLED` is set, it rolls them out over SSH.

## Consequences

- **Easier:**
  - Redis means more than one worker and lockout that holds across processes.
  - Every scheduled job runs, and pings a monitor.
  - Migrations run on every container start (`entrypoint.sh`).
  - Face-AI no longer depends on the office PC.
  - No public ports: the tunnel is the only way in.
- **Harder:** the operator owns OS updates and Docker on the host. Monthly
  `apt upgrade` and `docker compose pull` are now part of the routine.
- **Committed to:** the restore drill (`database/backups/restore.sh`) every
  quarter, and removing `render.yaml` and `render-deploy.yml` once traffic has
  moved.

## Alternatives considered

- **Stay on Render and pay for Redis and cron:** about the same cost as a VPS,
  but still no shell on the free plan and per-service pricing as more workers
  are added.
- **Office PC instead of a VPS:** same compose file, but exposed to power and
  internet outages at the office. It remains a fallback.
- **Postgres in compose:** would put database administration and backups on
  one host. Supabase keeps point-in-time recovery off the box.
