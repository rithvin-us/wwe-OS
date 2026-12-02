# syntax=docker/dockerfile:1
# Production image for the Django API and the scheduler.
# Build context is the repo root, because the API loads business modules from
# ../modules (see platform/config/settings.py):
#   docker build -f infrastructure/docker/backend.Dockerfile -t wwe-os-backend .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DJANGO_SETTINGS_MODULE=config.settings

# libreoffice renders DC and invoice PDFs; postgresql-client (17 on Debian
# trixie) is for the nightly pg_dump the scheduler runs.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        curl libreoffice-core libreoffice-writer default-jre-headless postgresql-client \
    && rm -rf /var/lib/apt/lists/*

# supercronic runs the scheduler's crontab in the foreground with logs on
# stdout. Pinned and checked against the release's published SHA1.
ARG SUPERCRONIC_VERSION=v0.2.52
ARG SUPERCRONIC_SHA1SUM=ceb24d8f00dd413eae87e7ff0b3b10d065acbf98
RUN curl -fsSLo /usr/local/bin/supercronic \
        "https://github.com/aptible/supercronic/releases/download/${SUPERCRONIC_VERSION}/supercronic-linux-amd64" \
    && echo "${SUPERCRONIC_SHA1SUM}  /usr/local/bin/supercronic" | sha1sum -c - \
    && chmod +x /usr/local/bin/supercronic

WORKDIR /app
COPY platform/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY platform/ /app/
COPY modules/ /modules/
COPY database/backups/backup.sh database/backups/restore.sh database/backups/upload_backup.py /opt/backups/
COPY infrastructure/docker/crontab /etc/wwe-os/crontab

RUN chmod +x /app/entrypoint.sh /opt/backups/backup.sh /opt/backups/restore.sh \
    && useradd --system --uid 10001 --home-dir /tmp app \
    && mkdir -p /app/staticfiles /var/backups/wwe-os \
    && chown -R app /app/staticfiles /var/backups/wwe-os
USER app
# LibreOffice writes its profile under $HOME.
ENV HOME=/tmp

EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=30s --retries=5 \
    CMD curl -fsS http://localhost:8000/healthz || exit 1

ENTRYPOINT ["/app/entrypoint.sh"]
