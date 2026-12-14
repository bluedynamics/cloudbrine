# Cloudbrine

Cloudbrine is a family of open source packages for running Plone on PostgreSQL and on Kubernetes.
It rests on three ideas:

1. **Your data, open to SQL.**
   Cloudbrine Database (`zodb-pgjsonb`) stores ZODB object state as JSONB in PostgreSQL.
   Cloudbrine Catalog (`plone.pgcatalog`) keeps the Plone catalog in the same database.
   Query both with SQL from any PostgreSQL client, without a running Plone.
2. **Images without the overhead.**
   Cloudbrine Imagescaling (`plone.pgthumbor`) hands image scaling to Thumbor.
   Thumbor makes each scale on request, and Plone writes nothing to the database per scale.
   With Cloudbrine Database S3 Blobs (`zodb-s3blobs`) installed and a bucket configured, Cloudbrine Database puts large blobs in S3 and keeps small ones in PostgreSQL.
3. **At home on Kubernetes.**
   Cloudbrine Deployment CDK8s (`cdk8s-plone`) generates the Kubernetes manifests for Plone.
   cloud-vinyl runs Vinyl Cache clusters as a Kubernetes operator.
   Cloudbrine Deployment Config (`plone.registryfromenviron`) overrides Plone registry values from environment variables.

Website: <https://cloudbrine.org>

This repository is the workspace.
It holds the development setups, the source of the website, the shared working rules and the list of source repositories.
The packages live in their own repositories.

## Packages

Each package has a product name, which the website uses, and a package name, which you install.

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

The workspace also lists two packages from the Plone organization that work with Cloudbrine: [plone.observability](https://github.com/plone/plone.observability) and [cookiecutter-zope-instance](https://github.com/plone/cookiecutter-zope-instance).

## Get the sources

```bash
./bootstrap-sources.sh
```

The script clones every repository from `sources.ini` into `sources/`.
It needs `uvx`.
Checkouts with local changes are left alone.
The clones use HTTPS.
If you have push access, mxdev pushes over SSH.

## Setups

Both setups need Docker.
Each has its own README with the full steps.
Run one setup at a time, because both use the same ports for nginx, Zope and Volto.

- [`setups/devall`](setups/devall/README.md) is for local development.
  It starts PostgreSQL, Apache Tika and nginx as containers.
  Plone and Thumbor run as host processes, and the Cloudbrine packages are installed editable from `sources/`.
  Volto is optional.
- [`setups/production-like`](setups/production-like/README.md) installs the released PyPI versions of the packages.
  It starts PostgreSQL, Apache Tika, a Tika worker, Thumbor, nginx and an observability backend as containers.
  Plone still runs as a host process.
  This setup has no Kubernetes, no cloud-vinyl and no S3.
  Volto is optional.

## Site

[`site/`](site/) is the source of the website: a Sphinx project with pages in MyST Markdown and the Shibuya theme.
A GitHub workflow tests and builds the site when it changes, deploys it from `main` and rebuilds it every six hours.

Install, test and build it from the repository root:

```bash
uv venv site/.venv
uv pip install --python site/.venv -r site/requirements.txt
site/.venv/bin/pytest site/tests
site/.venv/bin/sphinx-build -W --keep-going -b dirhtml site/sources site/html
```

The workflow also checks the prose of the pages:

```bash
bash site/check-prose.sh $(find site/sources -name '*.md' -not -name about.md)
```

Without `site/sources/_data/status.json` the status board shows "n/a".
`site/scripts/fetch_status.py` writes that file.
With a `GITHUB_TOKEN` in the environment it also fetches the counts of open issues and pull requests.

`site/sources/_data/packages.yaml` is the one list of families and packages.
The family pages, the status board, the license table and the status fetcher all read it.
Some tests count the families and packages with literal numbers.
They fail on purpose when you add a package.
Check the pages, the register and the license table before you update the numbers.

[`site/CLAIMS.md`](site/CLAIMS.md) is the register of every statement the site makes about what the packages and the setups can do.
Each row holds the statement word for word, its page and the evidence.
A change to such a sentence changes its row in the same commit.
Tests check that every row stands on its page.
They also check that every prose sentence and list item on the landing, family, status and "Get started" pages has a row.
Sentences that only navigate are exempt by name in the test.

`site/requirements.in` names the direct dependencies.
`site/requirements.txt` pins every package the build installs, for Python 3.13 as in the workflow.
To update the pins, run the command below and open a pull request with the result.
CI then builds the site with the new versions before they reach `main`.

```bash
uv pip compile --universal --python-version 3.13 --upgrade site/requirements.in -o site/requirements.txt
```

## Working in this repository

The working rules, such as always using a git worktree, are in [`CLAUDE.md`](CLAUDE.md).

## License

The code in this repository is licensed under the [MIT License](LICENSE).
The images in [`artwork/`](artwork/README.md) are licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
So are the images in `site/sources/_static/` that are made from them: `hero.webp`, `og-image.jpg`, `logo.png`, `favicon.ico` and `apple-touch-icon.png`.
The Inter typeface in `site/sources/_static/fonts/` is licensed under the SIL Open Font License 1.1, see [`OFL.txt`](site/sources/_static/fonts/OFL.txt).
`site/check-prose.sh` comes from [plone-doc-style-skill](https://github.com/plone/plone-doc-style-skill) under the MIT License, Copyright (c) 2026 Jens Klein and contributors.

Copyright (c) 2026 Klein & Partner KG
