---
description: Cloudbrine Imagescaling (plone.pgthumbor) hands image scaling from Plone to Thumbor.
---

# Cloudbrine Imagescaling

Cloudbrine Imagescaling (`plone.pgthumbor`) hands image scaling from Plone to [Thumbor](https://www.thumbor.org/), an open source image processing server.
It replaces Plone's `@@images` view.
It runs on Cloudbrine Database (`zodb-pgjsonb`) and Cloudbrine Catalog (`plone.pgcatalog`).
The family serves the second of the {ref}`three ideas <ideas>`: images without the overhead.

## Packages

```{cloudbrine-packages} imagescaling
```

## How the parts work together

Two packages share the work.
Cloudbrine Imagescaling runs in Plone, and Cloudbrine Imagescaling Blob Loader (`zodb-pgjsonb-thumborblobloader`) runs in Thumbor.

1. Plone puts a signed Thumbor URL into the page for each image scale.
   The URL names the blob by its object ID and transaction ID.
2. The browser loads the scale directly from Thumbor.
3. Thumbor checks the signature.
4. The blob loader reads the image from the `blob_state` table of Cloudbrine Database, or from S3.
   It needs no running Plone for this.
5. Thumbor scales the image and serves it.

The exception is a request to Plone's own `@@images` address of a scale, which Plone answers with a redirect to Thumbor.

By default, Thumbor and the blob loader serve a public image from the URL and the stored blob, without asking Plone.
Plone decides whether an image is public when it builds the URL.
It looks this up in PostgreSQL, where Cloudbrine Catalog keeps the allowed roles of each content object.
For images that are not public, the blob loader brings a handler that asks Plone whether the visitor may see the image.

Plone writes nothing to the database per scale.
Plone stores one capped copy of an image only when the original exceeds a size limit or has to be converted to sRGB.
Thumbor then reads that copy instead of the original.
The original stays unchanged.

A changed image gets a new transaction ID and with it a new URL.
No cache has to be invalidated.

The [documentation of Cloudbrine Imagescaling](https://bluedynamics.github.io/plone-pgthumbor/) covers both packages, from the installation to the Thumbor configuration.
