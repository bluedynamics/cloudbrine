# Rescued from `sources/z3blobs/` (2026-05-29)

Five design documents salvaged before deleting the misnamed `sources/z3blobs/`
scratch directory. The folder was a stale plone-pgcatalog working copy with
its git remote rewritten to point at `bluedynamics/zodb-s3blobs` — but the
actual zodb-s3blobs source was never checked out there. See cleanup discussion
in commit history around 2026-05-29.

## Contents

All five docs describe work that is **already implemented** in the canonical
repos as of 2026-05-29. They are kept here for the design rationale and as a
historical artifact of the planning process.

| File | Belongs to | Implementation status |
|---|---|---|
| `2026-03-30-decoupled-blob-upload.md` (plan) | zodb-pgjsonb + zodb-convert | merged — see `zodb-pgjsonb/src/zodb_pgjsonb/blob_sink.py` (`BlobSink`, `InlineBlobSink`, `BackgroundBlobSink`, `DeferredBlobSink`) |
| `2026-03-30-incremental-parallel-import.md` (plan) | zodb-convert | merged — see `zodb-convert/src/zodb_convert/cli.py` (`--incremental` flag, `get_incremental_start_tid`) |
| `2026-03-30-incremental-parallel-import-design.md` (spec) | zodb-pgjsonb | spec for the above plan; merged (issue `bluedynamics/zodb-pgjsonb#24`) |
| `2026-03-30-relstorage-tid-compat.md` (plan) | zodb-s3blobs | merged — see `zodb-s3blobs/src/zodb_s3blobs/storage.py` (`_ensure_relstorage_lock_early`); issue `bluedynamics/zodb-s3blobs#8` closed |
| `2026-03-30-s3-multipart-fix-design.md` (spec) | zodb-s3blobs | spec for multipart handling; implemented in `zodb-s3blobs/src/zodb_s3blobs/s3client.py` |

## What was NOT rescued (verified obsolete)

- A branch `fix/brain-geturl-use-globalrequest` pointing at commits already on
  `plone-pgcatalog/main`
- Two stashed file modifications (`search.py`, `test_slow_queries.py`) — the
  refactor they describe (`_log_all_queries_enabled`, `_truncate_params_repr`)
  is already on `plone-pgcatalog/main`, with additional improvements on top
- Build artifacts (`src/zodb_s3blobs/__pycache__/`, `_version.py`) from a long-
  ago `pip install -e .`
- mxdev output files (`requirements-mxdev.txt`, `constraints-mxdev.txt`)
