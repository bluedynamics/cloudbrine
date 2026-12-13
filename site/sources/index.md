---
layout: landing
description: Cloudbrine is a family of open source packages for running Plone on PostgreSQL and on Kubernetes.
---

(hero)=

# Plone on PostgreSQL, at home on Kubernetes

:::{container} cb-hero-lead
Cloudbrine is a family of open source packages for Plone.
They move data, catalog and image scaling out of the pickle jar and into PostgreSQL, S3 and Thumbor.
:::

:::{container} cb-hero-actions
[Get started](get-started.md) [See how it fits together](#fits-together)
:::

<img class="cb-hero-image" src="_static/hero.webp" width="1024" height="683" alt="A blue elephant behind a dashboard, among glass jars of pickles and data.">

```{toctree}
:hidden:

database
catalog
imagescaling
deployment
get-started
status
about
```

(ideas)=

## Three ideas

:::::{container} cb-ideas
::::{container} cb-idea
```{rubric} Your data, open to SQL
:heading-level: 3
```

Cloudbrine Database (`zodb-pgjsonb`) stores ZODB object state as JSONB in PostgreSQL.
Cloudbrine Catalog (`plone.pgcatalog`) keeps the Plone catalog in the same database.
Query both with SQL from any PostgreSQL client, without a running Plone.

:::{container} cb-tags
[Database](database.md) [Catalog](catalog.md)
:::
::::

::::{container} cb-idea
```{rubric} Images without the overhead
:heading-level: 3
```

Cloudbrine Imagescaling (`plone.pgthumbor`) hands image scaling to Thumbor.
Thumbor makes each scale on request, and Plone writes nothing to the database per scale.
Plone stores one capped copy of an image only when the original exceeds a size limit or has to be converted to sRGB.
With Cloudbrine Database S3 Blobs (`zodb-s3blobs`) installed and a bucket configured, Cloudbrine Database puts large blobs in S3 and keeps small ones in PostgreSQL.

:::{container} cb-tags
[Imagescaling](imagescaling.md) [Database S3 Blobs](database.md)
:::
::::

::::{container} cb-idea
```{rubric} At home on Kubernetes
:heading-level: 3
```

Cloudbrine Deployment CDK8s (`cdk8s-plone`) generates the Kubernetes manifests for Plone.
cloud-vinyl runs Vinyl Cache clusters as a Kubernetes operator.
Cloudbrine Deployment Config (`plone.registryfromenviron`) overrides Plone registry values from environment variables.

:::{container} cb-tags
[Deployment](deployment.md)
:::
::::
:::::

(families)=

## Four families

```{cloudbrine-families}
```

(fits-together)=

## How it fits together

<figure class="cb-stack">
<figcaption><a href="deployment/">Kubernetes</a></figcaption>
<ul class="cb-stack-parts">
<li class="cb-stack-cache"><strong>Vinyl Cache</strong> <ul><li><a href="deployment/">cloud-vinyl</a></li></ul></li>
<li class="cb-stack-plone"><strong>Plone</strong> <ul><li><a href="catalog/">Catalog</a></li><li><a href="imagescaling/">Imagescaling</a></li><li><a href="deployment/">Config</a></li></ul></li>
<li class="cb-stack-thumbor"><strong>Thumbor</strong> <ul><li><a href="imagescaling/">Blob Loader</a></li></ul></li>
<li class="cb-stack-postgresql"><strong>PostgreSQL</strong> <ul><li><a href="database/">objects as JSONB</a></li><li><a href="catalog/">catalog</a></li><li><a href="database/">small blobs</a></li></ul></li>
<li class="cb-stack-s3"><strong>S3</strong> <ul><li><a href="database/">large blobs</a></li></ul></li>
</ul>
</figure>

The labels link to the family pages.
PostgreSQL and S3 can also run outside the cluster.

(try-it)=

## Try it on your machine

The Cloudbrine repository has a setup called `production-like` that installs the Plone packages as released versions from PyPI.
It starts PostgreSQL, Apache Tika, a Tika worker, Thumbor, nginx and Grafana as containers, and runs Plone as a process on your host.
You see Cloudbrine Database, Cloudbrine Catalog and Cloudbrine Imagescaling at work, and Grafana shows the metrics and traces of [plone.observability](https://plone.github.io/plone.observability/).
The setup has no Kubernetes, no cloud-vinyl and no S3.

```shell
git clone https://github.com/bluedynamics/cloudbrine.git
cd cloudbrine/setups/production-like
```

[Get started](get-started.md) has the remaining steps.

(small-things)=

## And the small things

- Full-text search inside PDFs and Office documents with Apache Tika, in Cloudbrine Catalog (`plone.pgcatalog`)
- Migration from FileStorage or RelStorage to PostgreSQL that resumes after an interruption, with Cloudbrine Database Convert (`zodb-convert`)
- History-preserving mode with undo, or history-free mode, in Cloudbrine Database (`zodb-pgjsonb`)
- A readiness probe that checks the ZODB connection, with [plone.observability](https://plone.github.io/plone.observability/)
- OpenTelemetry traces down to single viewlets and portlets, with [plone.observability](https://plone.github.io/plone.observability/)

(status)=

## Current versions

```{cloudbrine-status}
:compact:
```

See the [status page](status.md) for the full board.
