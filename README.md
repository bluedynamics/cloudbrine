# Cloudbrine

Cloudbrine is a set of packages that run Plone on PostgreSQL, S3 and
Kubernetes. It rests on three ideas:

1. You can analyze your data outside Plone, with PostgreSQL and JSONB.
2. Image scales live outside the database and Plone. S3 and Thumbor serve them,
   so there is less overhead.
3. The Deployment family provides tools to deploy, cache and configure Plone
   on Kubernetes: `cdk8s-plone` generates the manifests, `cloud-vinyl` operates
   Vinyl Cache clusters, and `plone.registryfromenviron` takes registry values
   from environment variables.

Website: <https://cloudbrine.org>

This repository is the workspace. It holds the development setups, the shared
working rules and the list of source repositories. The packages live in their
own repositories.

## Packages

| Family | Product name | Package | Repository |
|---|---|---|---|
| Database | Cloudbrine Database | `zodb-pgjsonb` | [bluedynamics/zodb-pgjsonb](https://github.com/bluedynamics/zodb-pgjsonb) |
| Database | Cloudbrine Database Codec | `zodb-json-codec` | [bluedynamics/zodb-json-codec](https://github.com/bluedynamics/zodb-json-codec) |
| Database | Cloudbrine Database S3 Blobs | `zodb-s3blobs` | [bluedynamics/zodb-s3blobs](https://github.com/bluedynamics/zodb-s3blobs) |
| Database | Cloudbrine Database Convert | `zodb-convert` | [bluedynamics/zodb-convert](https://github.com/bluedynamics/zodb-convert) |
| Catalog | Cloudbrine Catalog | `plone.pgcatalog` | [bluedynamics/plone-pgcatalog](https://github.com/bluedynamics/plone-pgcatalog) |
| Imagescaling | Cloudbrine Imagescaling | `plone.pgthumbor` | [bluedynamics/plone-pgthumbor](https://github.com/bluedynamics/plone-pgthumbor) |
| Imagescaling | Cloudbrine Imagescaling Blob Loader | `zodb-pgjsonb-thumborblobloader` | [bluedynamics/zodb-pgjsonb-thumborblobloader](https://github.com/bluedynamics/zodb-pgjsonb-thumborblobloader) |
| Deployment | Cloudbrine Deployment CDK8s | `cdk8s-plone` | [bluedynamics/cdk8s-plone](https://github.com/bluedynamics/cdk8s-plone) |
| Deployment | cloud-vinyl (role: Cache) | `cloud-vinyl` | [bluedynamics/cloud-vinyl](https://github.com/bluedynamics/cloud-vinyl) |
| Deployment | Cloudbrine Deployment Config | `plone.registryfromenviron` | [bluedynamics/plone-registryfromenviron](https://github.com/bluedynamics/plone-registryfromenviron) |

The workspace also lists two packages from the Plone organization that work
with Cloudbrine: [plone.observability](https://github.com/plone/plone.observability)
and [cookiecutter-zope-instance](https://github.com/plone/cookiecutter-zope-instance).

## Get the sources

```bash
./bootstrap-sources.sh
```

The script clones every repository from `sources.ini` into `sources/`. It
needs `uvx`. Checkouts with local changes are left alone. The clones use
HTTPS. If you have push access, mxdev pushes over SSH.

## Setups

Both setups need Docker. Each has its own README with the full steps.

- [`setups/devall`](setups/devall/README.md) is for local development. It
  starts PostgreSQL, Apache Tika and nginx as containers. Plone and Thumbor
  run as host processes, and the Cloudbrine packages are installed editable
  from `sources/`. Volto is optional.
- [`setups/production-like`](setups/production-like/README.md) installs the
  released PyPI versions of the packages. It starts PostgreSQL, Apache Tika, a
  Tika worker, Thumbor, nginx and an observability backend as containers.
  Plone still runs as a host process. This setup has no Kubernetes, no
  cloud-vinyl and no S3. Volto is optional.

## Working in this repository

The working rules, such as always using a git worktree, are in
[`CLAUDE.md`](CLAUDE.md).

## License

The code in this repository is licensed under the [MIT License](LICENSE). The
images in [`artwork/`](artwork/README.md) are licensed under
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

Copyright (c) 2026 Klein & Partner KG
