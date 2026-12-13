# devall — all sources, local dev iteration

Runs the full cloudbrine chain (zodb-json-codec → zodb-pgjsonb → plone-pgcatalog
→ plone-pgthumbor, plus the Thumbor loader) with all five cloudbrine packages
installed editable from `../../sources/`. PostgreSQL, Apache Tika and nginx
run as containers, and so does the optional Volto frontend. Plone (Zope) and
Thumbor run as host processes via mxmake.

## Quick start

```bash
cp .env.example .env
make up           # docker stack + install both venvs
make plone-site   # one-shot: create the Plone site
make plone-run    # Zope on :8081 (foreground)
# in another terminal:
make thumbor-run  # Thumbor on :8888 (foreground)
```

Browse to **http://localhost:8080/Plone** (nginx → Zope on 8081).
Signed Thumbor URLs reach Thumbor via **http://localhost:8080/thumbor/…**.
Default admin login: **admin / admin** (set in `.env`).

## Volto frontend

```bash
make up-volto      # purges + recreates the site with distribution=volto
make plone-run     # restart Zope after the site recreate
```

Volto runs on **http://localhost:3000** (Razzle calls the backend through
nginx at :8080). Switch back with `make up-classic`.

## What runs where

| Component | Where | Port |
|---|---|---|
| PostgreSQL 17 | container | 5432 |
| Apache Tika | container | 9998 |
| nginx | container | 8080 (public entry) |
| Plone (Zope) | host (mxmake) | 8081 |
| Thumbor + loader | host (mxmake) | 8888 |
| Volto frontend (optional) | container, `volto` profile | 3000 |

## Layout

- `plone/` — mxmake project: Plone 6.2 backend + 4 editable cloudbrine sources
  (Python 3.14, uv)
- `thumbor/` — mxmake project: Thumbor + loader from source
  (Python 3.13 because thumbor 7.7.7 pins Pillow<11 which has no 3.14 wheels)
- `compose.yml` — postgres, tika, nginx, (volto profile)
- `nginx/default.conf` — reverse proxy
- `.env` — your local overrides (created from `.env.example`)

## Editing sources

The four cloudbrine packages in `plone/` and the loader in `thumbor/` are
installed editable from `../../sources/`. Restart Zope or Thumbor after
editing Python files (no auto-reload).

## Cleanup

```bash
make down         # stop containers, keep venvs and pgdata
make clean        # full teardown: venvs, mxmake artifacts, pgdata volume
```

## Notes / known things

- The `instance-from-environment.yaml` override warning during `make install`
  is cosmetic — our `include.mk` recipe takes precedence over mxmake's stub
  recipe for the same path.
- mxmake 2.2.0's `plone-site.py.tpl` has a bug with multi-line `extension_ids`,
  so this setup ships its own `plone/plone-site.py` script.
- Each mxmake project has a `preseed.yaml` that's consumed by `mxmake init`
  during bootstrap (mxmake's `init` is interactive without a preseed).

## Relation to per-source dev folders

The per-source `development/`, `tryout/`, `example/` folders in each
`sources/*/` directory remain useful for focused single-component testing.
`devall/` is the canonical "everything together" entry point.
