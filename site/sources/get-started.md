---
description: Try Cloudbrine Database (zodb-pgjsonb), Cloudbrine Catalog (plone.pgcatalog) and Cloudbrine Imagescaling (plone.pgthumbor) on your machine with the production-like setup of the Cloudbrine repository.
---

# Get started

The Cloudbrine repository has a setup called `production-like` that installs the Plone packages as released versions from PyPI.
It runs Plone with Cloudbrine Database (`zodb-pgjsonb`), Cloudbrine Catalog (`plone.pgcatalog`) and Cloudbrine Imagescaling (`plone.pgthumbor`).
It starts PostgreSQL, Apache Tika, a Tika worker, Thumbor, nginx and Grafana as containers, and runs Plone as a process on your host.

## Prerequisites

- Docker with Docker Compose.
- GNU Make and Bash.
- uv, which the setup uses to create the Python 3.14 environment for Plone.
- Git, to clone the repository.
- The ports listed under "What runs where" must be free on your machine.

## Clone the repository

```bash
git clone https://github.com/bluedynamics/cloudbrine.git
cd cloudbrine/setups/production-like
```

## Start the setup

Only the optional `make seed` needs a checkout of `plone-pgcatalog` under `sources/` in the repository root.
Before `make seed`, run `../../bootstrap-sources.sh` once from `setups/production-like`.
The script clones all package repositories into `sources/`.

```bash
cp .env.example .env
make up           # docker stack + install plone venv (PyPI versions)
make plone-site   # create the Plone site
make plone-run    # Zope on :8081 (foreground)
make seed         # optional: populate with example content
```

`make plone-run` keeps Zope in the foreground.
Run `make seed` in a second terminal in the same folder.

Until Zope has started once, the Tika worker exits and Docker restarts it.
This is expected.

## Where to look

- `http://localhost:8080/` is the Plone site, served through nginx.
- The admin login is `admin` with the password `admin1234`.
  It is set in `.env` and is meant for a local machine only.
- `http://localhost:3001` is Grafana, with the metrics and traces of [plone.observability](https://plone.github.io/plone.observability/).
- `http://localhost:8082/ready` is the readiness probe of plone.observability.
- `http://localhost:8081/@@metrics` shows the metrics of Plone in the Prometheus format.

The [README of the setup](https://github.com/bluedynamics/cloudbrine/blob/main/setups/production-like/README.md) covers the optional Volto frontend, the pinned versions and the cleanup.

(what-runs-where)=

## What runs where

| Component | Where | Port |
|---|---|---|
| PostgreSQL 17 | container | 5433 (offset from devall) |
| Apache Tika | container | 9999 (offset from devall) |
| pgcatalog-tika-worker | container | none (polls postgres) |
| Thumbor (GHCR image) | container | none (reached via nginx /thumbor/) |
| nginx | container | 8080 (public entry) |
| Plone (Zope) | host (mxmake) | 8081 |
| plone.observability health server | host (mxmake) | 8082 |
| Volto frontend (optional) | container, `volto` profile | 3000 |
| Observability (grafana/otel-lgtm) | container | 3001 (Grafana), 4317/4318 (OTLP) |

The PostgreSQL and Tika ports are offset from those of `devall`, the development setup in the same repository.

(not-included)=

## What it leaves out

The setup runs on one machine and leaves out the parts of a deployment on Kubernetes:

- No Kubernetes.
  The containers run with Docker Compose.
- No cloud-vinyl.
  nginx takes its place in front of Plone and caches nothing.
- No S3.
  The setup does not install Cloudbrine Database S3 Blobs (`zodb-s3blobs`).
  All blobs stay in PostgreSQL.
- No Cloudbrine Deployment CDK8s (`cdk8s-plone`).
  Nothing generates Kubernetes manifests.
- Plone runs as a process on your host, without a container.

[Cloudbrine Deployment](deployment.md) is the family for running Plone on Kubernetes.
