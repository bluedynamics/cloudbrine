# production-like — releases from PyPI, container chain

Runs the cloudbrine chain using **released PyPI versions** of every package.
Thumbor and the pgcatalog-tika-worker run as docker containers; the Plone
backend itself still runs as a host process via mxmake (a containerized
backend image is a future step).

## Quick start

```bash
cp .env.example .env
make up           # docker stack + install plone venv (PyPI versions)
make plone-site   # create the Plone site
make plone-run    # Zope on :8081 (foreground)
make seed         # optional: populate with example content
```

Browse to **http://localhost:8080/Plone** (nginx → Zope on :8081).
Default admin login: **admin / admin1234** (set in `.env`).

## What runs where

| Component | Where | Port |
|---|---|---|
| PostgreSQL 17 | container | 5433 (offset from devall) |
| Apache Tika | container | 9999 (offset from devall) |
| pgcatalog-tika-worker | container | — (polls postgres) |
| Thumbor (GHCR image) | container | — (reached via nginx /thumbor/) |
| nginx | container | 8080 (public entry) |
| Plone (Zope) | host (mxmake) | 8081 |
| Volto frontend (optional) | container, `volto` profile | 3000 |

Ports are offset from `devall` so both setups can run side-by-side without
clashing.

## Volto frontend

```bash
make up-volto      # purges + recreates the site with distribution=volto
make plone-run     # restart Zope after the recreate
```

Volto runs on **http://localhost:3000**. Switch back with `make up-classic`.

## Released versions

Pinned in `plone/requirements.txt`:

- Plone 6.2.0
- plone.pgcatalog[tika] 1.0.0b64
- plone.pgthumbor 0.6.4
- zodb-pgjsonb 1.12.0
- zodb-json-codec 1.6.1

Update by bumping `requirements.txt` and running `make install`.

## Seed content

`make seed` runs `sources/plone-pgcatalog/example/scripts/seed_content.py`
against the live Plone instance. This is the **only** place production-like
reads the local `sources/` tree — for build-time tooling, NOT as an editable
runtime install.

## Cleanup

```bash
make down    # stop containers
make clean   # full teardown: venv, mxmake artifacts, pgdata volume
```

## Differences from devall

| | devall | production-like |
|---|---|---|
| cloudbrine packages | editable from `sources/` | pinned PyPI versions |
| thumbor | host process (mxmake) | GHCR container |
| tika worker | in-process (`PGCATALOG_TIKA_INPROCESS=true`) | standalone container |
| postgres port | 5432 | 5433 |
| tika port | 9998 | 9999 |
