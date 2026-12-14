---
description: Cloudbrine Catalog (plone.pgcatalog) keeps the Plone catalog in PostgreSQL, in the same rows as the object state.
---

# Cloudbrine Catalog

Cloudbrine Catalog (`plone.pgcatalog`) replaces the BTrees of the Plone catalog with SQL queries on PostgreSQL JSONB.
It is a drop-in replacement for Plone's `portal_catalog`.
It runs on Cloudbrine Database (`zodb-pgjsonb`).
The family serves the first of the {ref}`three ideas <ideas>`: your data, open to SQL.

## Packages

```{cloudbrine-packages} catalog
```

## How the parts work together

The family has one package, and its partner is [Cloudbrine Database](database.md).

- When Plone indexes an object, Cloudbrine Catalog extracts the index values and holds them until the commit.
- During the commit, Cloudbrine Database writes these values as extra columns on the row of the object.
- Object and catalog entry are written in the same transaction.
  A committed object never has a stale catalog entry.
- A catalog search becomes a SQL query.
  Cloudbrine Catalog adds the security filters for the current user before the query runs.
- The catalog stores no BTree objects in the ZODB.

Full-text search uses PostgreSQL text search with language-aware stemming.
BM25 ranking through VectorChord-BM25 is optional.
With Apache Tika, a background worker extracts the text of PDFs and Office documents and adds it to the full-text index.
The jobs for this worker wait in a queue in PostgreSQL.

Because the catalog lives in PostgreSQL, any PostgreSQL client can query it with SQL.

The [documentation of Cloudbrine Catalog](https://bluedynamics.github.io/plone-pgcatalog/) covers the installation, the migration from ZCatalog and the details of each query.
