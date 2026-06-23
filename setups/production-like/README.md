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
| plone.observability health server | host (mxmake) | 8082 |
| Volto frontend (optional) | container, `volto` profile | 3000 |
| Observability (grafana/otel-lgtm) | container | 3001 (Grafana), 4317/4318 (OTLP) |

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

Request metrics and the root request span come from two WSGI filters
(`opentelemetry`, `observability`) wired into the pipeline under `wsgi_filters` in
`plone/instance.yaml`. The package ships no `z3c.autoinclude` entry point, so its ZCML
is pulled in explicitly via `zcml_package_includes` in the same file.

> **Known issue (metrics scrape):** with `plone.observability==1.0.0b3` the Prometheus
> scrape is rejected (`invalid metric type "info"`) — the `@@metrics` payload mixes an
> OpenMetrics-only type into classic `text/plain; version=0.0.4`. Tracing and health
> probes are unaffected. Tracked upstream as
> [plone/plone.observability#18](https://github.com/plone/plone.observability/issues/18);
> bump the pin to the fixed release to get a green scrape.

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
