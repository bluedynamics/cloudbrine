---
description: Cloudbrine Imagescaling (plone.pgthumbor) hands image scaling from Plone to Thumbor.
---

# Cloudbrine Imagescaling

Cloudbrine Imagescaling (`plone.pgthumbor`) hands image scaling from Plone to [Thumbor](https://www.thumbor.org/), an open source image processing server.
It replaces Plone's `@@images` view.
It runs on Cloudbrine Database (`zodb-pgjsonb`).
The family serves the second of the {ref}`three ideas <ideas>`: images without the overhead.

## Packages

```{cloudbrine-packages} imagescaling
```

## How the parts work together

Two packages share the work.
Cloudbrine Imagescaling runs in Plone, and Cloudbrine Imagescaling Blob Loader (`zodb-pgjsonb-thumborblobloader`) runs in Thumbor.

1. Plone puts a signed Thumbor URL into the page for each image scale.
   The URL names the blob by its object ID and transaction ID.
2. Plone answers a request for a scale with a redirect to Thumbor.
3. Thumbor checks the signature.
4. The blob loader reads the image from the `blob_state` table of Cloudbrine Database, or from S3.
   It needs no running Plone for this.
5. Thumbor scales the image and serves it.

Plone writes nothing to the database per scale.
Plone stores one capped copy of an image only when the original exceeds a size limit or has to be converted to sRGB.
Thumbor then reads that copy instead of the original.
The original stays unchanged.

A changed image gets a new transaction ID and with it a new URL.
No cache has to be invalidated.
For images that are not public, the blob loader brings a handler that asks Plone whether the visitor may see the image.

The [documentation of Cloudbrine Imagescaling](https://bluedynamics.github.io/plone-pgthumbor/) covers both packages, from the installation to the Thumbor configuration.
