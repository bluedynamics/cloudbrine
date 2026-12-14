---
description: Cloudbrine Database (zodb-pgjsonb) stores ZODB object state as queryable JSONB in PostgreSQL.
---

# Cloudbrine Database

Cloudbrine Database (`zodb-pgjsonb`) is a ZODB storage adapter for PostgreSQL.
It stores ZODB object state as JSONB instead of pickle bytes.
ZODB still sees pickle bytes, and PostgreSQL sees queryable JSON.
The family serves the first of the {ref}`three ideas <ideas>`: your data, open to SQL.

## Packages

```{cloudbrine-packages} database
```

## How the parts work together

Cloudbrine Database Codec (`zodb-json-codec`) translates between pickle and JSON.
It is written in Rust.

- On write, the codec turns the pickle of each object into JSON, and PostgreSQL stores it as JSONB.
- On read, the codec turns the JSONB back into a pickle.
  Objects served from a cache skip this step.
- The references of each object go into a column of their own.
  Pack and garbage collection follow these references with SQL inside PostgreSQL.
- Application servers that share the database learn about each commit through PostgreSQL LISTEN/NOTIFY.

Without S3, all blobs go to PostgreSQL.
With S3 configured, Cloudbrine Database keeps blobs below a size threshold in PostgreSQL and puts larger ones in S3.
For the S3 access it uses Cloudbrine Database S3 Blobs (`zodb-s3blobs`) as a library.
Used on its own, Cloudbrine Database S3 Blobs wraps a ZODB storage such as FileStorage or RelStorage and stores its blobs in S3.

Cloudbrine Database Convert (`zodb-convert`) copies data between two ZODB storages.
It moves an existing FileStorage or RelStorage database to Cloudbrine Database, blobs included.
An interrupted migration resumes with `--incremental`.

[Cloudbrine Catalog](catalog.md) (`plone.pgcatalog`) builds on Cloudbrine Database and writes the catalog into extra columns of the same rows.

The [documentation of Cloudbrine Database](https://bluedynamics.github.io/zodb-pgjsonb/) has the configuration, the schema and the migration steps.
