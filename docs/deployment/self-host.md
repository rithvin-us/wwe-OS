# Self-hosting the backend

The production backend runs as one Docker Compose stack on a single machine
([ADR-0002](../adr/0002-self-hosted-backend.md)). The web app stays on
Vercel. This page covers first setup, deploys, backups and monitoring.

## What runs where

| Piece | Where | Defined in |
| --- | --- | --- |
| API, scheduler, Telegram bot, Face-AI, Redis, tunnel | The server, via Docker Compose | `infrastructure/docker/compose.prod.yml` |
| Database | Supabase (managed PostgreSQL) | `DATABASE_URL` |
| Uploaded files | Cloudflare R2 | `STORAGE_S3_*` |
| Database backups | The server (14 days) plus a separate R2 bucket | `database/backups/backup.sh` |
| Web app | Vercel | `infrastructure/vercel/` |

Nothing on the server listens on a public port. Cloudflare Tunnel connects
outwards and routes `api.<domain>` to `backend:8000`.

## First setup

1. **Server.** A VPS with 4 vCPU and 8 GB RAM (Face-AI needs about 2 GB),
   Ubuntu 24.04, Docker Engine and the compose plugin. Create a `deploy` user
   in the `docker` group, with SSH key login only.
2. **Tunnel.**
   - In Cloudflare Zero Trust, create a tunnel and copy its token.
   - Add a public hostname: `api.<domain>` to `http://backend:8000`.
3. **R2.** Create two buckets: one for files, one for backups. Create an API
   token with read and write access to both. Add a 90-day lifecycle rule to
   the backup bucket.
4. **Code and settings.** Run:
   ```bash
   git clone https://github.com/rithvin-us/wwe-OS.git ~/wwe-os && cd ~/wwe-os
   cp infrastructure/docker/.env.prod.example infrastructure/docker/.env.prod
   chmod 600 infrastructure/docker/.env.prod   # then fill it in
   ```
5. **Start.** Log in to GHCR with a read-only token, then bring the stack up:
   ```bash
   docker login ghcr.io
   docker compose -f infrastructure/docker/compose.prod.yml --env-file infrastructure/docker/.env.prod up -d
   curl -s https://api.<domain>/readyz   # database ok, cache ok (not "local")
   ```
   The backend runs migrations on every start, so the first start also
   creates the schema.
6. **Point the web app at it.** On Vercel, set `INTERNAL_API_URL` /
   `PLATFORM_API_URL` to `https://api.<domain>`. Set `CORS_ALLOWED_ORIGINS`
   in `.env.prod` to the Vercel URL.
7. **Automatic deploys.** In the GitHub repo, set the variables and secrets
   that `.github/workflows/deploy.yml` lists, then set variable
   `DEPLOY_ENABLED=true`.
8. **Retire Render.** Once the new stack has served traffic for a week,
   suspend the Render services and delete `render.yaml` and
   `.github/workflows/render-deploy.yml`.

## Deploys

Every push to `main` that passes CI builds three images and pushes them to
GHCR, tagged with the commit SHA: `wwe-os-backend`, `wwe-os-telegram-bot`
and `wwe-os-face-ai`. With `DEPLOY_ENABLED=true`, the workflow then connects
to the server over SSH and runs `docker compose pull && up -d` with that tag.
It waits up to 5 minutes for `/readyz`.

**Roll back.** Run the same command with the previous SHA:

```bash
IMAGE_TAG=<previous-sha> docker compose -f infrastructure/docker/compose.prod.yml --env-file infrastructure/docker/.env.prod up -d
```

Migrations don't roll back on their own. Check the PR for any that need it.

## Scheduled jobs

The `scheduler` container runs `pipeline_tick --loop` and the crontab in
`infrastructure/docker/crontab`. Times are Asia/Kolkata.

| When | Job |
| --- | --- |
| Every 5 minutes | `automation_run_due`, `alerts_check_due` |
| 06:30 daily | `contracts_expiry_scan` |
| 02:15 daily | `backup.sh` |

Create one healthchecks.io check per job and put its ping URL in
`HC_PING_*`. A job that stops running then raises an alert.

## Backups and the restore drill

`backup.sh` does the following:

1. Dumps `BACKUP_DATABASE_URL` with `pg_dump -Fc`. Use the Supabase session
   pooler or the direct URL; the transaction pooler can't dump.
2. Checks that the dump can be read by `pg_restore`.
3. Uploads it to `BACKUP_S3_BUCKET` and confirms the uploaded size.
4. Deletes local copies older than 14 days.
5. Records the run on the Backups page.

**Quarterly drill.** Restore the latest dump into a scratch database and
compare row counts with the live app:

```bash
docker compose -f infrastructure/docker/compose.prod.yml exec scheduler \
  /bin/sh -c 'ls -1t /var/backups/wwe-os/*.dump | head -1'
docker compose -f infrastructure/docker/compose.prod.yml exec scheduler \
  sh /opt/backups/restore.sh /var/backups/wwe-os/<file>.dump "$SCRATCH_DATABASE_URL"
```

`restore.sh` refuses to write to `DATABASE_URL` unless
`RESTORE_INTO_LIVE=yes` is set. Use that only for a real recovery.

## Monitoring

- **Errors:** set `SENTRY_DSN`. No user details, request bodies, SQL
  parameters or local variables are sent.
- **Uptime:** an uptime check on `https://api.<domain>/readyz` every minute.
- **Metrics:** set `METRICS_TOKEN` and scrape `/metrics` with
  `Authorization: Bearer <token>`.
- **Logs:** `LOG_FORMAT=json`. Read them with `docker compose logs -f backend`.
