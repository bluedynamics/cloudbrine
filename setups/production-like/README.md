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

Browse to **http://localhost:8080/** (nginx → Zope on :8081).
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
| plone.observability health server | host (mxmake) | 8082 |
| Volto frontend (optional) | container, `volto` profile | 3000 |
| Observability (grafana/otel-lgtm) | container | 3001 (Grafana), 4317/4318 (OTLP) |

The PostgreSQL and Tika ports are offset from `devall`. Both setups use 8080
for nginx, 8081 for Zope and 3000 for Volto. Run one setup at a time.

## Volto frontend

```bash
make up-volto      # purges + recreates the site with distribution=volto
make plone-run     # restart Zope after the recreate
```

Volto runs on **http://localhost:3000**. Switch back with `make up-classic`.

## Released versions

Pinned in `plone/requirements.txt`:

- Plone 6.2.2
- plone.pgcatalog[tika] 1.0.0
- plone.pgthumbor 0.7.2
- zodb-pgjsonb 1.19.2
- zodb-json-codec 1.7.0
- plone.observability[opentelemetry] 1.2.0

Update by bumping `requirements.txt` and running `make install`.
plone.pgcatalog is pinned a second time in `plone/Dockerfile.tika-worker`;
bump both, then `docker compose build tika-worker`.

Releases that add a GenericSetup upgrade step need it run once after the
restart (Site Setup > Add-ons, or `@@plone-upgrade`). Coming from the
previous pin (pgcatalog rc9), plone.pgcatalog 1.0.0 runs profile steps
6 → 7 → 8 → 9 → 10:

- 6 → 7 (rc11): removes catalog rows that deletes left behind with a
  path that is not rooted (pgcatalog #290). One SQL statement.
- 7 → 8 (rc11): recomputes the security indexes of rows whose
  `allowed_roles` is only `Manager`, as pasted content got them
  (pgcatalog #291). Security fix.
- 8 → 9 (1.0.0): removes tools, PAS plugins and actions that catalog
  rebuilds had cataloged (pgcatalog #279).
- 9 → 10 (1.0.0): migrates `_catalog` again and recatalogs rows with
  incomplete catalog data (pgcatalog #301). The recataloged files are
  queued for Tika extraction again.

Start Zope before the tika-worker, then run the steps. Afterwards every
count of the SQL check in the plone.pgcatalog how-to "Upgrade
plone.pgcatalog" is 0
(https://bluedynamics.github.io/plone-pgcatalog/how-to/upgrade.html).
Rows whose metadata a partial reindex cut before rc12 (brains return
`created` and `modified` as strings) need `refreshCatalog()`. Since 1.0.0,
search text that ZCTextIndex rejects raises `ParseError`, as in ZCatalog.
Plone's search views catch it.

plone.pgcatalog 1.0.0 requires zodb-pgjsonb >= 1.18.0. zodb-pgjsonb 1.19
requires zodb-s3blobs >= 1.2.0 for its `[s3]` extra; production-like does
not use S3, so it does not install it. plone.observability 1.2.0 changed
what `plone_zodb_connections`, `plone_process_rss_bytes` and
`plone_zodb_cache_size_bytes` report (now the real values instead of
settings or peaks); dashboards built on the old values change shape.

## Seed content

`make seed` runs `sources/plone-pgcatalog/example/scripts/seed_content.py`
against the live Plone instance. This is the **only** place production-like
reads the local `sources/` tree — for build-time tooling, NOT as an editable
runtime install.

## Observability

`plone.observability` adds Kubernetes-style health probes, Prometheus metrics and
optional OpenTelemetry tracing. The `grafana/otel-lgtm` backend (a single container
bundling an OTLP collector, Prometheus, Tempo and Grafana) collects both.

- **Health probes** (host process): `curl localhost:8082/live` · `/ready` · `/startup`
  (port 8082, because 8081 is taken by Zope — set via `PLONE_OBSERVABILITY_HEALTH_PORT`).
- **Metrics:** `@@metrics` at the Zope root — `curl localhost:8081/@@metrics`
  (Prometheus text; `Accept: application/json` for JSON). The bundled Prometheus
  scrapes this via `observability/prometheus.yaml`.
- **Tracing:** auto-enables when `OTEL_EXPORTER_OTLP_ENDPOINT` is set (`.env`); spans are
  pushed over OTLP/gRPC to `:4317`.
- **Grafana UI:** http://localhost:3001 (Prometheus + Tempo datasources preconfigured).

As of `plone.observability==1.0.0b4`, three serving-only paste filters are wired into the
pipeline under `wsgi_filters` in `plone/instance.yaml`: `healthserver` (starts the health
server), `opentelemetry` (root request span + tracer activation) and `observability`
(request metrics). These filters run when the WSGI pipeline is built — **before** Zope
applies `zope.conf`'s `<environment>` section — so `PLONE_OBSERVABILITY_HEALTH_PORT` and
the `OTEL_*` vars are set as **plain process env vars** in `.env` (not
`INSTANCE_environment_DICT_*`, which would be applied too late).

The package ships no `z3c.autoinclude` entry point, so its ZCML (the `@@metrics` view,
metric providers and the zodb readiness check) is pulled in explicitly via
`zcml_package_includes` in the same file — tracked upstream as
[plone/plone.observability#21](https://github.com/plone/plone.observability/issues/21).
Once that lands, the `zcml_package_includes` line can be dropped.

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
