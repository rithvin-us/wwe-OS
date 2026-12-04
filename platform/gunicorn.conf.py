"""Gunicorn config, read automatically from the working directory.

On Render, apply pending database migrations before the server starts.

The free instance type has no shell and no `preDeployCommand`, so without this
migrations only ran when someone ran them by hand, and a deploy could ship
code that expects columns the database does not have yet (2026-12-04: HR
returned 500 on `hr_employee.permanent_address`).

This runs at start, not in the build, on purpose (see render.yaml): if the
database is unreachable the build still succeeds and the server still starts.
A failed migration is logged and the server comes up anyway, so `/healthz`
stays green and `/readyz` reports the database problem.

The Docker image already migrates in `entrypoint.sh`, so this only runs when
Render's `RENDER` environment variable is set.
"""

from __future__ import annotations

import os
import subprocess
import sys


def on_starting(server) -> None:
    if not os.environ.get("RENDER"):
        return
    server.log.info("Applying database migrations before start")
    result = subprocess.run(
        [sys.executable, "manage.py", "migrate", "--noinput"],
        check=False,
    )
    if result.returncode != 0:
        server.log.error(
            "migrate exited with %s; starting anyway. Check /readyz and run "
            "`python manage.py migrate` once the database is reachable.",
            result.returncode,
        )
