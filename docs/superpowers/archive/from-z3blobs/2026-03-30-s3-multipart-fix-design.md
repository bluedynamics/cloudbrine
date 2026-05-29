# Fix S3 Multipart Uploads for Ceph-Based Providers

**Date:** 2026-03-30

## Problem

boto3 >= 1.36.0 (January 2025) changed the default upload behavior to
automatically send CRC checksum headers (`x-amz-checksum-crc64nvme`) and use
`x-amz-content-sha256: STREAMING-UNSIGNED-PAYLOAD-TRAILER`. Ceph/RadosGW-based
S3 providers (Hetzner, DigitalOcean Spaces, etc.) do not support these headers
and return `400 Bad Request`.

PR #9 worked around this by raising the multipart threshold to 500 MB (later
5 GB), effectively disabling multipart uploads. This sacrifices retry safety
(failed uploads restart from zero), parallel part uploads (slower for large
blobs), and makes blobs >5 GB impossible to upload.

## Root Cause

Not a multipart issue. The 400 comes from boto3's new default checksum headers,
which are sent on *all* uploads (including single PUT). Multipart just hits it
more visibly because each UploadPart call sends the headers.

## Fix

### 1. Add checksum compatibility config (s3client.py)

Add two parameters to the botocore `Config` constructor:

```python
config = Config(
    request_checksum_calculation="when_required",
    response_checksum_validation="when_required",
    s3={"addressing_style": addressing_style},
    connect_timeout=connect_timeout,
    read_timeout=read_timeout,
    max_pool_connections=50,
)
```

These tell boto3 to only send checksums when the S3 API requires them (e.g.
`DeleteObjects`), not on every upload. Safe for all providers including AWS —
checksums are still sent where the API mandates them.

### 2. Remove multipart_threshold workaround

- Remove `multipart_threshold` constructor parameter
- Remove `_DEFAULT_MULTIPART_THRESHOLD` constant
- Remove `S3_MULTIPART_THRESHOLD` env var override
- Remove `TransferConfig` instance (`self._transfer_config`)
- Remove `Config=self._transfer_config` from `upload_file()` call
- Let boto3 use its default 8 MB threshold

### 3. Replace with `s3_max_concurrency` parameter

The existing `max_concurrency=1` in `TransferConfig` is a useful tuning knob
(controls how many threads upload parts of a single file in parallel). Keep it
as a constructor parameter:

```python
def __init__(
    self,
    bucket_name,
    ...
    s3_max_concurrency=1,
):
    ...
    self._transfer_config = TransferConfig(
        max_concurrency=s3_max_concurrency,
    )
```

- Default 1: safe for migration (where N worker threads already do concurrent
  uploads, so N * 10 internal threads would exhaust the connection pool).
- Users can raise it for normal Zope operation where large individual blob
  uploads benefit from parallel parts.
- `Config=self._transfer_config` stays on `upload_file()` call.

### 4. Add s3transfer version constraint

In `pyproject.toml`:

```toml
"boto3>=1.36.0",
"s3transfer>=0.11.2",
```

- Bump boto3 minimum to 1.36.0 (the version that introduced the checksum
  change — older versions don't need the fix and don't have
  `request_checksum_calculation`).
- Add s3transfer as a direct dependency at >= 0.11.2 (earlier versions
  ignore `when_required` and apply checksums anyway, bug fixed in 0.11.2).
  It's a transitive dep of boto3 but pinning it directly ensures the fix.

### 5. Update CHANGES.md

Replace the 1.0.5 entry:

```markdown
## 1.0.6

- Fix S3 multipart uploads failing on Ceph-based providers (Hetzner,
  DigitalOcean Spaces, etc.) with `400 Bad Request`. Root cause: boto3
  >= 1.36.0 sends CRC checksum headers that non-AWS backends reject.
  Fixed by setting `request_checksum_calculation="when_required"` in the
  botocore Config. Multipart uploads now work correctly on all providers.
- Remove `multipart_threshold` parameter and `S3_MULTIPART_THRESHOLD`
  env var (workaround no longer needed).
- Add `s3_max_concurrency` parameter (default: 1) to control parallel
  part upload threads per file.
- Require `s3transfer >= 0.11.2`.
```

## Scope

- **z3blobs only** — the fix is entirely in `s3client.py` + `pyproject.toml`
- **No zodb-pgjsonb changes** — no ZConfig keys added or removed
- **No config needed** — works transparently for all S3 providers
- **Backwards compatible** — `multipart_threshold` was only in 1.0.5
  (released today), low adoption risk

## Testing

- Existing S3 tests should pass (they don't hit real S3)
- The real validation is a Hetzner upload test with a blob > 8 MB (crosses
  the multipart threshold). This should succeed where it previously returned
  400.
- If CI has moto-based S3 mocking, multipart uploads should work there too
  (moto supports multipart).
