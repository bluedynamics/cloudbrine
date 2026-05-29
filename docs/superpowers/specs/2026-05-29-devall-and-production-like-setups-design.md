# devall and production-like setups — design

**Date:** 2026-05-29
**Status:** brainstormed, awaiting implementation plan
**Scope:** add two canonical mxmake-driven entry points under `setups/` that run the full zodb-pgjsonb + plone-pgcatalog + plone-pgthumbor chain end-to-end. Existing per-source `development/`, `tryout/`, `example/` folders stay as focused single-component test rigs.

## Goal

Replace the "where do I run the whole thing together?" confusion (currently scattered across `sources/*/development/`, `sources/*/tryout/`, `sources/*/example/`) with two clearly-named entry points:

- **`setups/devall/`** — local development iteration: all cloudbrine packages installed editable from `sources/`, only PostgreSQL and Tika as docker containers, Plone backend and Thumbor loader run as host processes via mxmake. Tika worker runs in-process inside Zope for fast dev loop.
- **`setups/production-like/`** — pre-prod / staging-like end-to-end exercise: all **runtime** packages from PyPI releases (no editable installs in the venv), Thumbor and a standalone Tika worker run as docker containers, Plone backend still runs as a host process via mxmake (containerizing the Plone image is a future step). Includes a `make seed` target for repeatable content seeding. The local `sources/` checkouts are still used for *tooling* (the seed script lives in `plone-pgcatalog/example/scripts/`) — but no cloudbrine package is installed editable.

## The chain

```
                            ┌────────────┐
                            │  postgres  │ (container, both setups)
                            └─────┬──────┘
                                  │
              ┌───────────────────┼──────────────────────┐
              │                   │                      │
   zodb-pgjsonb (storage)   plone.pgcatalog        plone.pgthumbor
   uses zodb-json-codec       (PG-backed         (Plone-side Thumbor
   (Rust transcoder)          catalog + Tika      integration; signs
                               text extraction)   URLs, ACL probes)
              │                   │                      │
              └─────────── Plone backend ────────────────┘
                                  │
                                  │   (separate process / venv)
                                  ▼
              ┌────────────────────────────────────────┐
              │   zodb-pgjsonb-thumborblobloader       │
              │   (Thumbor + custom loader on :8888)   │
              │   reads blob_state.bytea from PG       │
              └────────────────────────────────────────┘
                                  │
                            ┌─────┴───────┐
                            │    tika     │ (container, both setups)
                            └─────────────┘
```

**plone-pgcatalog depends on zodb-pgjsonb (>=1.1).** Tika is used by plone-pgcatalog only (async text extraction queue), not by Plone's portal_transforms.

**Out of scope for both setups:**
- `z3blobs` — uses RelStorage; alternative chain, not stacked with zodb-pgjsonb. (Folder is currently inconsistent — pyproject says `plone.pgcatalog`; `src/` has `zodb_s3blobs`. Cleanup is tracked separately, not in this design.)
- `cdk8s-plone` — k8s/CDK only.
- `zodb-convert` — one-shot CLI, not a runtime component.

## Layout

```
cloudbrine/
└── setups/
    ├── devall/
    │   ├── README.md
    │   ├── Makefile             # orchestrator, delegates to sub-Makefiles
    │   ├── compose.yml          # postgres + tika + nginx + (volto profile)
    │   ├── .env.example
    │   ├── nginx/
    │   │   └── default.conf
    │   ├── plone/               # mxmake project #1 — Plone backend
    │   │   ├── mx.ini
    │   │   ├── requirements.txt
    │   │   ├── instance.yaml    # cookiecutter-zope-instance base config
    │   │   └── include.mk
    │   └── thumbor/             # mxmake project #2 — Thumbor + loader
    │       ├── mx.ini
    │       ├── requirements.txt
    │       ├── thumbor.conf
    │       └── include.mk
    │
    └── production-like/
        ├── README.md
        ├── Makefile             # orchestrator
        ├── compose.yml          # postgres + tika + thumbor + tika-worker + nginx + (volto)
        ├── .env.example
        ├── nginx/
        │   └── default.conf
        └── plone/               # mxmake project — Plone backend from PyPI
            ├── mx.ini
            ├── requirements.txt
            ├── instance.yaml
            ├── Dockerfile.tika-worker
            └── include.mk
```

## Tooling baseline (both setups)

- **Python**: 3.14 via uv (`PYTHON_PACKAGE_INSTALLER = uv`, `UV_PYTHON = 3.14`). Plone 6.2 advertises 3.10–3.13 in classifiers but runs on 3.14 per maintainer confirmation; uv builds C extensions from source where needed.
- **mxmake topics**: `core.mxenv`, `core.sources`, `applications.zope`, `applications.plone`. Custom hooks via `include.mk` only — no shell scripts that bypass the make dependency graph.
- **Configuration source of truth**: committed `mx.ini` + `requirements.txt` + `instance.yaml`. `Makefile` and `.mxmake/files/` are generated artifacts (gitignored). No preseed file (the chicken-and-egg between preseed and committed mx.ini isn't worth the modest line savings for 3 projects).
- **Plone version**: 6.2.0 stable.
- **Plone site distribution**: chosen at site-create time. Both `plone.classicui` and `plone.volto` installed in the venv so the choice is config-only.
- **Compose profile `volto`**: optional, brings up `plone/plone-frontend:latest` and (in the orchestrator) swaps the `[plone-site] distribution` value to `volto`.

## devall — mxmake project files

### `setups/devall/plone/mx.ini`

```ini
[settings]
mxmake-topics =
    core.mxenv
    core.sources
    applications.zope
    applications.plone
default-target = ../../../sources

[core.mxenv]
PYTHON_PACKAGE_INSTALLER = uv
UV_PYTHON = 3.14

[applications.zope]
ZOPE_CONFIGURATION_FILE = instance-from-environment.yaml

[applications.plone]
PLONE_SITE_CREATE_FAIL_IF_EXISTS = False

[plone-site]
distribution = classic
site_id = Plone
title = Cloudbrine devall
extension_ids =
    plone.pgcatalog:default
    plone.pgthumbor:default

[zodb-json-codec]
vcs = fs
url = zodb-json-codec

[zodb-pgjsonb]
vcs = fs
url = zodb-pgjsonb

[plone.pgcatalog]
vcs = fs
url = plone-pgcatalog

[plone.pgthumbor]
vcs = fs
url = plone-pgthumbor
```

### `setups/devall/plone/requirements.txt`

```
Plone==6.2.0
plone.classicui
plone.volto
plone.pgcatalog
plone.pgthumbor
```

### `setups/devall/plone/instance.yaml` (base)

```yaml
default_context:
  target: instance
  db_storage: pgjsonb
  wsgi_listen: "0.0.0.0:8081"
```

The actual file consumed by cookiecutter is `instance-from-environment.yaml`, produced by `transform_from_environment.py` merging `INSTANCE_*` env vars onto this base.

### `setups/devall/plone/include.mk`

```makefile
# Hook: build instance-from-environment.yaml from base + env vars
# before cookiecutter-zope-instance runs.

INSTANCE_MERGED := instance-from-environment.yaml

$(INSTANCE_MERGED): instance.yaml
	python3 ../../../sources/cookiecutter-zope-instance/helpers/transform_from_environment.py

# Make the zope instance target depend on the merged file
ZOPE_INSTANCE_TARGET_DEPS += $(INSTANCE_MERGED)
```

### `setups/devall/thumbor/mx.ini`

```ini
[settings]
mxmake-topics =
    core.mxenv
    core.sources
default-target = ../../../sources

[core.mxenv]
PYTHON_PACKAGE_INSTALLER = uv
UV_PYTHON = 3.14

[zodb-pgjsonb-thumborblobloader]
vcs = fs
url = zodb-pgjsonb-thumborblobloader
extras = s3
```

### `setups/devall/thumbor/requirements.txt`

```
zodb-pgjsonb-thumborblobloader[s3]
```

### `setups/devall/thumbor/include.mk`

```makefile
thumbor-run: $(INSTALL_TARGET)
	$(VENV_FOLDER)/bin/thumbor --conf=$(realpath thumbor.conf) --port=8888
.PHONY: thumbor-run
```

### `setups/devall/thumbor/thumbor.conf`

Sourced from existing `sources/zodb-pgjsonb-thumborblobloader/thumbor.conf` template, parameterised by env vars at thumbor startup (Thumbor reads env vars natively, no pre-render step needed).

## devall — compose & orchestrator

### `setups/devall/compose.yml`

```yaml
services:
  postgres:
    image: postgres:17
    environment:
      POSTGRES_USER: zodb
      POSTGRES_PASSWORD: zodb
      POSTGRES_DB: zodb
    ports: ["5432:5432"]
    volumes: [pgdata:/var/lib/postgresql/data]
    healthcheck:
      test: ["CMD", "pg_isready", "-U", "zodb"]
      interval: 5s

  tika:
    image: apache/tika:latest-full
    ports: ["9998:9998"]

  nginx:
    image: nginx:alpine
    ports: ["8080:80"]
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
    extra_hosts:
      - "host.docker.internal:host-gateway"

  volto:
    image: plone/plone-frontend:latest
    profiles: ["volto"]
    environment:
      RAZZLE_INTERNAL_API_PATH: http://host.docker.internal:8081/Plone
      RAZZLE_API_PATH: http://localhost:8080
    extra_hosts:
      - "host.docker.internal:host-gateway"
    ports: ["3000:3000"]

volumes:
  pgdata:
```

### `setups/devall/nginx/default.conf` (sketch)

```
server {
    listen 80;

    location /thumbor/ {
        rewrite ^/thumbor/(.*)$ /$1 break;
        proxy_pass http://host.docker.internal:8888;
    }

    location / {
        proxy_pass http://host.docker.internal:8081/VirtualHostBase/http/$host:8080/Plone/VirtualHostRoot/;
    }
}
```

Volto profile rewrites `location /` to `http://volto:3000` (separate config swapped in by the orchestrator).

### `setups/devall/Makefile`

```makefile
.PHONY: up up-volto down clean logs install plone-site plone-run thumbor-run

# Default env exports — read from .env if present
include .env
export

up:
	docker compose up -d
	$(MAKE) -C plone install
	$(MAKE) -C thumbor install

up-volto:
	# Switch the [plone-site] distribution in mx.ini before regenerating
	sed -i 's/^distribution = .*/distribution = volto/' plone/mx.ini
	$(MAKE) -C plone mxmake-init
	docker compose --profile volto up -d
	$(MAKE) -C plone install
	$(MAKE) -C plone plone-site-recreate

down:
	docker compose --profile volto down

clean: down
	$(MAKE) -C plone clean
	$(MAKE) -C thumbor clean
	docker compose down -v

logs:
	docker compose logs -f

install:
	$(MAKE) -C plone install
	$(MAKE) -C thumbor install

plone-site:
	$(MAKE) -C plone plone-site-create

plone-run:
	$(MAKE) -C plone zope-start

thumbor-run:
	$(MAKE) -C thumbor thumbor-run
```

### `setups/devall/.env.example`

```bash
# DB
INSTANCE_db_pgjsonb_dsn=dbname=zodb user=zodb password=zodb host=localhost port=5432
PGJSONB_DSN=dbname=zodb user=zodb password=zodb host=localhost port=5432
PGTHUMBOR_DSN=dbname=zodb user=zodb password=zodb host=localhost port=5432

# Plone env vars (passed via cookiecutter INSTANCE_environment_DICT_*)
INSTANCE_environment_DICT_PGCATALOG_TIKA_URL=http://localhost:9998
INSTANCE_environment_DICT_PGCATALOG_TIKA_INPROCESS=true
INSTANCE_environment_DICT_PGTHUMBOR_SERVER_URL=http://localhost:8080/thumbor
INSTANCE_environment_DICT_PGTHUMBOR_SECURITY_KEY=dev-secret-key

# Thumbor
PGTHUMBOR_SECURITY_KEY=dev-secret-key
ALLOW_UNSAFE_URL=True
```

## production-like — mxmake project files

### `setups/production-like/plone/mx.ini`

```ini
[settings]
mxmake-topics =
    core.mxenv
    applications.zope
    applications.plone

[core.mxenv]
PYTHON_PACKAGE_INSTALLER = uv
UV_PYTHON = 3.14

[applications.zope]
ZOPE_CONFIGURATION_FILE = instance-from-environment.yaml

[applications.plone]
PLONE_SITE_CREATE_FAIL_IF_EXISTS = False

[plone-site]
distribution = classic
site_id = Plone
title = Cloudbrine
extension_ids =
    plone.pgcatalog:default
    plone.pgthumbor:default
```

### `setups/production-like/plone/requirements.txt`

```
Plone==6.2.0
plone.classicui
plone.volto
plone.pgcatalog==1.0.0b64
plone.pgthumbor==0.6.4
zodb-pgjsonb==1.12.0
zodb-json-codec==1.6.1
```

### `setups/production-like/plone/instance.yaml` (base)

Same as devall, but `wsgi_listen: "0.0.0.0:8081"` and **no** `PGCATALOG_TIKA_INPROCESS=true` — the standalone worker container handles extraction.

### `setups/production-like/plone/include.mk`

```makefile
INSTANCE_MERGED := instance-from-environment.yaml

$(INSTANCE_MERGED): instance.yaml
	# transform_from_environment.py is shipped in cookiecutter-zope-instance;
	# in production-like it's pulled from PyPI's cookiecutter-zope-instance
	# extras, or we vendor the script into setups/production-like/plone/
	python3 transform_from_environment.py

ZOPE_INSTANCE_TARGET_DEPS += $(INSTANCE_MERGED)

seed: plone-site-create
	$(VENV_FOLDER)/bin/zconsole run instance/etc/zope.conf \
	  ../../../sources/plone-pgcatalog/example/scripts/seed_content.py
.PHONY: seed
```

(Vendoring the small `transform_from_environment.py` helper here avoids depending on the cookiecutter-zope-instance source tree in production-like.)

### `setups/production-like/plone/Dockerfile.tika-worker`

```dockerfile
FROM python:3.14-slim
RUN pip install --no-cache plone.pgcatalog==1.0.0b64
USER 1000
ENTRYPOINT ["pgcatalog-tika-worker"]
```

### `setups/production-like/compose.yml`

```yaml
services:
  postgres:   # same as devall
  tika:       # same as devall

  thumbor:
    image: ghcr.io/bluedynamics/zodb-pgjsonb-thumborblobloader:latest
    environment:
      PGTHUMBOR_DSN: "dbname=zodb user=zodb password=zodb host=postgres"
      THUMBOR_SECURITY_KEY: ${PGTHUMBOR_SECURITY_KEY}
      PGTHUMBOR_PLONE_AUTH_URL: "http://host.docker.internal:8081/Plone"
    extra_hosts:
      - "host.docker.internal:host-gateway"
    depends_on:
      postgres:
        condition: service_healthy

  tika-worker:
    build:
      context: ./plone
      dockerfile: Dockerfile.tika-worker
    environment:
      TIKA_WORKER_DSN: "dbname=zodb user=zodb password=zodb host=postgres"
      TIKA_WORKER_URL: http://tika:9998
    depends_on:
      postgres:
        condition: service_healthy
      tika:
        condition: service_started

  nginx:    # same shape as devall
  volto:    # same as devall, profile: volto

volumes:
  pgdata:
```

### `setups/production-like/Makefile`

Same shape as devall's, plus:

```makefile
seed:
	$(MAKE) -C plone seed
.PHONY: seed
```

No `thumbor-run` target — thumbor is a compose service.

## Acceptance

### devall

1. From a fresh checkout: `cp .env.example .env && make up && make plone-site && make plone-run` brings Plone up on `http://localhost:8080/Plone` (via nginx) with all four sources installed editable.
2. Editing `sources/zodb-pgjsonb/src/...` and restarting Plone (no reinstall) picks up the change.
3. `make thumbor-run` brings Thumbor up; nginx routes `/thumbor/unsafe/.../<zoid>/<tid>` to it and an image stored in pgjsonb is returned.
4. `make up-volto` swaps the front to Volto on the same `:8080` URL, edits `[plone-site] distribution = volto` in `mx.ini`, runs `mxmake init` to regenerate the plone-site script, and recreates the Plone site (DB volume is preserved; the Plone site object inside it is purged and recreated).
5. Tika extraction: uploading a PDF and waiting for the in-process worker produces searchable text via plone-pgcatalog.

### production-like

1. From a fresh checkout: `make up && make plone-site` brings up the full stack with all packages from PyPI (`pip list` shows no editable installs of cloudbrine packages).
2. `make seed` populates the site with the existing seed_content from `sources/plone-pgcatalog/example/scripts/seed_content.py` (the script is consumed as tooling — it is not an installed Python package).
3. Thumbor served from GHCR container; signed URLs work (security key matches Plone's setting).
4. `pgcatalog-tika-worker` service is the only thing extracting text; `PGCATALOG_TIKA_INPROCESS` is unset in the Plone env.

## Verification items deferred to implementation

| # | Item | Fallback if it fails |
|---|---|---|
| 1 | `PLONE_SITE_CREATE_FAIL_IF_EXISTS = False` makes `plone-site-create` idempotent | Use `plone-site-recreate` as the canonical target |
| 2 | mxmake `applications.zope`'s `ZOPE_INSTANCE_TARGET_DEPS` extension hook exists by that name | Patch the `instance.yaml` step into the target chain by overriding the topic's target name in include.mk |
| 3 | mxdev `fs` with `default-target = ../../../sources` and `url = <basename>` correctly produces editable installs against the existing checkouts (no clone) | Drop mxdev sources block; add `pip install -e ../../../sources/X` calls to include.mk |
| 4 | `up-volto`'s `sed`-then-`mxmake init` cycle is non-destructive of the user's local mx.ini edits | Split into two files `mx.ini.classic`, `mx.ini.volto`, orchestrator symlinks |
| 5 | uv builds all Plone C extensions for Python 3.14 | Drop to `UV_PYTHON = 3.13` (one-line change) until Plone updates classifiers |

## Z3blobs folder cleanup (tracked separately)

`sources/z3blobs/` is currently inconsistent (pyproject + README say `plone.pgcatalog`; `src/` has `zodb_s3blobs`). The PyPI name of the actual package is `zodb-s3blobs`. Cleanup deferred — not blocking this design.
