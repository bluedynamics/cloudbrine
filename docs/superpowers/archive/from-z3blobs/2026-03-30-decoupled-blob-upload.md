# Decoupled Blob Upload Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Decouple S3 blob uploads from PG writes during parallel migration so PG throughput is not gated by S3 latency.

**Architecture:** Introduce a `BlobSink` abstraction that replaces the direct `_upload_s3_blobs()` call in `_batch_write_blobs`. Three implementations: `InlineBlobSink` (current blocking behavior), `BackgroundBlobSink` (in-process queue + thread pool), and `DeferredBlobSink` (manifest file for later upload). The sink is created in `_copyTransactionsFrom_parallel` based on a `blob_mode` parameter and threaded through the call chain. zodb-convert gains CLI flags to select the mode.

**Tech Stack:** Python, threading (Queue, ThreadPoolExecutor), zodb-pgjsonb, zodb-convert

---

## Scope

This plan covers two packages:
- **zodb-pgjsonb** (Tasks 1-4): BlobSink abstraction + wiring into parallel copy
- **zodb-convert** (Tasks 5-6): CLI flags + manifest upload command

## File Structure

| File | Action | Responsibility |
|------|--------|----------------|
| `zodb-pgjsonb/src/zodb_pgjsonb/blob_sink.py` | Create | BlobSink protocol, InlineBlobSink, BackgroundBlobSink, DeferredBlobSink |
| `zodb-pgjsonb/src/zodb_pgjsonb/storage.py` | Modify | Wire blob_sink into `_batch_write_blobs`, `_write_prepared_transaction`, `_write_worker`, `_copyTransactionsFrom_parallel`, `copyTransactionsFrom` |
| `zodb-pgjsonb/tests/test_blob_sink.py` | Create | Unit tests for all three sink types |
| `zodb-convert/src/zodb_convert/cli.py` | Modify | `--background-blobs`, `--deferred-blobs`, `--upload-blobs` flags |
| `zodb-convert/src/zodb_convert/copier.py` | Modify | Pass `blob_mode` through `_try_parallel_delegation` |
| `zodb-convert/src/zodb_convert/manifest.py` | Create | Manifest upload tool (reads TSV, uploads to S3) |
| `zodb-convert/tests/test_copier.py` | Modify | Tests for new blob_mode delegation |

## Key Design Decisions

**Temp file lifecycle:** PG bytea blob temp files are deleted immediately after reading into memory (in `_batch_write_blobs`). S3 blob temp files are owned by the sink — `InlineBlobSink` and `BackgroundBlobSink` delete after upload; `DeferredBlobSink` preserves them (needed for later upload via manifest).

**PG consistency during migration:** S3 blob metadata rows (`blob_state` with `s3_key` set, `data=NULL`) are inserted into PG immediately, even if the S3 upload hasn't completed yet. This is safe because nobody reads the target database during migration. `drain()` at the end ensures all uploads finish before the migration is declared complete.

**Backpressure:** `BackgroundBlobSink` uses a bounded `ThreadPoolExecutor` (max 16 workers). The `submit()` call blocks if all workers are busy, naturally throttling PG workers that produce blobs faster than S3 can absorb.

---

### Task 1: BlobSink protocol + InlineBlobSink

**Files:**
- Create: `zodb-pgjsonb/src/zodb_pgjsonb/blob_sink.py`
- Create: `zodb-pgjsonb/tests/test_blob_sink.py`

- [ ] **Step 1: Write failing test for InlineBlobSink**

```python
# tests/test_blob_sink.py
import os
import pytest
from unittest.mock import MagicMock

from zodb_pgjsonb.blob_sink import InlineBlobSink


class TestInlineBlobSink:
    def test_submit_uploads_file(self, tmp_path):
        s3 = MagicMock()
        sink = InlineBlobSink(s3)
        blob = tmp_path / "test.blob"
        blob.write_bytes(b"data")

        sink.submit(str(blob), "blobs/key.blob", 1, 4)

        s3.upload_file.assert_called_once_with(str(blob), "blobs/key.blob")

    def test_submit_retries_on_failure(self, tmp_path):
        s3 = MagicMock()
        s3.upload_file.side_effect = [Exception("S3 down"), None]
        sink = InlineBlobSink(s3, max_retries=2, retry_base_delay=0)
        blob = tmp_path / "test.blob"
        blob.write_bytes(b"data")

        sink.submit(str(blob), "blobs/key.blob", 1, 4)

        assert s3.upload_file.call_count == 2

    def test_submit_raises_after_retries_exhausted(self, tmp_path):
        s3 = MagicMock()
        s3.upload_file.side_effect = Exception("permanent")
        sink = InlineBlobSink(s3, max_retries=2, retry_base_delay=0)
        blob = tmp_path / "test.blob"
        blob.write_bytes(b"data")

        with pytest.raises(Exception, match="permanent"):
            sink.submit(str(blob), "blobs/key.blob", 1, 4)

    def test_submit_deletes_temp_file(self, tmp_path):
        s3 = MagicMock()
        sink = InlineBlobSink(s3)
        blob = tmp_path / "test.blob"
        blob.write_bytes(b"data")

        sink.submit(str(blob), "blobs/key.blob", 1, 4, cleanup_path=str(blob))

        assert not blob.exists()

    def test_drain_is_noop(self):
        sink = InlineBlobSink(MagicMock())
        sink.drain()  # should not raise

    def test_close_is_noop(self):
        sink = InlineBlobSink(MagicMock())
        sink.close()  # should not raise
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/test_blob_sink.py -v`
Expected: ImportError (blob_sink module doesn't exist)

- [ ] **Step 3: Implement BlobSink protocol and InlineBlobSink**

```python
# src/zodb_pgjsonb/blob_sink.py
"""Pluggable blob upload sinks for parallel migration.

BlobSink decouples S3 blob uploads from PG writes during
copyTransactionsFrom. Three modes:

- InlineBlobSink: upload in the calling thread (blocking, current behavior)
- BackgroundBlobSink: upload via background thread pool (PG continues)
- DeferredBlobSink: write manifest file, upload later via CLI tool
"""
from __future__ import annotations

import contextlib
import logging
import os
import time
from typing import Protocol


logger = logging.getLogger(__name__)

_DEFAULT_MAX_RETRIES = 3
_DEFAULT_RETRY_BASE_DELAY = 2.0


def _upload_with_retry(s3_client, blob_path, s3_key, zoid, size,
                       max_retries=_DEFAULT_MAX_RETRIES,
                       retry_base_delay=_DEFAULT_RETRY_BASE_DELAY):
    """Upload a single blob to S3 with exponential-backoff retry."""
    if size >= 10_000_000:
        logger.info(
            "Uploading blob oid=0x%016x (%s) to S3 ...",
            zoid, _fmt_size(size),
        )
    t0 = time.time()
    last_exc = None
    for attempt in range(max_retries):
        try:
            s3_client.upload_file(blob_path, s3_key)
            break
        except Exception as exc:
            last_exc = exc
            if attempt < max_retries - 1:
                delay = retry_base_delay * (2 ** attempt)
                logger.warning(
                    "S3 upload oid=0x%016x attempt %d/%d failed (%s), "
                    "retrying in %.0fs ...",
                    zoid, attempt + 1, max_retries, exc, delay,
                )
                time.sleep(delay)
    else:
        raise last_exc  # type: ignore[misc]
    elapsed = time.time() - t0
    if elapsed >= 5.0:
        logger.info(
            "S3 upload oid=0x%016x (%s) took %.0fs",
            zoid, _fmt_size(size), elapsed,
        )


def _fmt_size(size):
    if size >= 1_000_000_000:
        return f"{size / 1_000_000_000:.1f} GB"
    if size >= 1_000_000:
        return f"{size / 1_000_000:.1f} MB"
    if size >= 1_000:
        return f"{size / 1_000:.0f} KB"
    return f"{size} B"


class BlobSink(Protocol):
    """Protocol for blob upload destinations."""

    def submit(self, blob_path: str, s3_key: str, zoid: int, size: int,
               cleanup_path: str | None = None) -> None:
        """Submit a blob for upload. May block (inline) or enqueue (background)."""
        ...

    def drain(self) -> None:
        """Wait for all pending uploads to complete. Raises on failures."""
        ...

    def close(self) -> None:
        """Drain and release resources."""
        ...


class InlineBlobSink:
    """Upload blobs synchronously in the calling thread (current behavior)."""

    def __init__(self, s3_client, max_retries=_DEFAULT_MAX_RETRIES,
                 retry_base_delay=_DEFAULT_RETRY_BASE_DELAY):
        self._s3 = s3_client
        self._max_retries = max_retries
        self._retry_base_delay = retry_base_delay

    def submit(self, blob_path, s3_key, zoid, size, cleanup_path=None):
        _upload_with_retry(
            self._s3, blob_path, s3_key, zoid, size,
            self._max_retries, self._retry_base_delay,
        )
        if cleanup_path:
            with contextlib.suppress(OSError):
                os.unlink(cleanup_path)

    def drain(self):
        pass

    def close(self):
        pass
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/test_blob_sink.py::TestInlineBlobSink -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/zodb_pgjsonb/blob_sink.py tests/test_blob_sink.py
git commit -m "feat: add BlobSink protocol and InlineBlobSink

Extractable upload-with-retry logic and a synchronous sink that
reproduces current inline upload behavior. Foundation for
background and deferred blob upload modes."
```

---

### Task 2: BackgroundBlobSink

**Files:**
- Modify: `zodb-pgjsonb/src/zodb_pgjsonb/blob_sink.py`
- Modify: `zodb-pgjsonb/tests/test_blob_sink.py`

- [ ] **Step 1: Write failing tests for BackgroundBlobSink**

```python
# Add to tests/test_blob_sink.py
import threading

from zodb_pgjsonb.blob_sink import BackgroundBlobSink


class TestBackgroundBlobSink:
    def test_submit_returns_immediately(self, tmp_path):
        """submit() should not block waiting for upload."""
        s3 = MagicMock()
        barrier = threading.Event()
        original_upload = s3.upload_file

        def slow_upload(*a, **kw):
            barrier.wait(timeout=5)

        s3.upload_file = slow_upload
        sink = BackgroundBlobSink(s3, max_workers=2)
        blob = tmp_path / "test.blob"
        blob.write_bytes(b"data")

        sink.submit(str(blob), "blobs/key.blob", 1, 4)
        # If submit blocked, we'd never get here
        barrier.set()
        sink.close()

    def test_drain_waits_for_uploads(self, tmp_path):
        s3 = MagicMock()
        completed = []

        def track_upload(path, key):
            time.sleep(0.05)
            completed.append(key)

        s3.upload_file = track_upload
        sink = BackgroundBlobSink(s3, max_workers=2)

        for i in range(5):
            blob = tmp_path / f"blob{i}"
            blob.write_bytes(b"data")
            sink.submit(str(blob), f"blobs/{i}.blob", i, 4)

        sink.drain()
        assert len(completed) == 5

    def test_drain_raises_on_failure(self, tmp_path):
        s3 = MagicMock()
        s3.upload_file.side_effect = Exception("fail")
        sink = BackgroundBlobSink(s3, max_workers=1,
                                  max_retries=1, retry_base_delay=0)
        blob = tmp_path / "test.blob"
        blob.write_bytes(b"data")

        sink.submit(str(blob), "blobs/key.blob", 1, 4)

        with pytest.raises(RuntimeError, match="blob upload.*failed"):
            sink.drain()

    def test_submit_cleans_temp_after_upload(self, tmp_path):
        s3 = MagicMock()
        sink = BackgroundBlobSink(s3, max_workers=1)
        blob = tmp_path / "test.blob"
        blob.write_bytes(b"data")

        sink.submit(str(blob), "blobs/key.blob", 1, 4, cleanup_path=str(blob))
        sink.drain()

        assert not blob.exists()

    def test_close_drains_and_shuts_down(self, tmp_path):
        s3 = MagicMock()
        sink = BackgroundBlobSink(s3, max_workers=1)
        blob = tmp_path / "test.blob"
        blob.write_bytes(b"data")

        sink.submit(str(blob), "blobs/key.blob", 1, 4)
        sink.close()

        s3.upload_file.assert_called_once()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/test_blob_sink.py::TestBackgroundBlobSink -v`
Expected: ImportError

- [ ] **Step 3: Implement BackgroundBlobSink**

Add to `src/zodb_pgjsonb/blob_sink.py`:

```python
from concurrent.futures import Future
from concurrent.futures import ThreadPoolExecutor

_DEFAULT_BACKGROUND_WORKERS = 16


class BackgroundBlobSink:
    """Upload blobs via a background thread pool, decoupled from PG workers."""

    def __init__(self, s3_client, max_workers=_DEFAULT_BACKGROUND_WORKERS,
                 max_retries=_DEFAULT_MAX_RETRIES,
                 retry_base_delay=_DEFAULT_RETRY_BASE_DELAY):
        self._s3 = s3_client
        self._max_retries = max_retries
        self._retry_base_delay = retry_base_delay
        self._pool = ThreadPoolExecutor(max_workers=max_workers)
        self._futures: list[Future] = []
        self._errors: list[Exception] = []
        self._closed = False

    def _do_upload(self, blob_path, s3_key, zoid, size, cleanup_path):
        try:
            _upload_with_retry(
                self._s3, blob_path, s3_key, zoid, size,
                self._max_retries, self._retry_base_delay,
            )
        finally:
            if cleanup_path:
                with contextlib.suppress(OSError):
                    os.unlink(cleanup_path)

    def submit(self, blob_path, s3_key, zoid, size, cleanup_path=None):
        if self._closed:
            raise RuntimeError("BlobSink is closed")
        fut = self._pool.submit(
            self._do_upload, blob_path, s3_key, zoid, size, cleanup_path,
        )
        self._futures.append(fut)

    def drain(self):
        errors = []
        for fut in self._futures:
            try:
                fut.result()
            except Exception as exc:
                errors.append(exc)
        self._futures.clear()
        if errors:
            self._errors.extend(errors)
            raise RuntimeError(
                f"{len(errors)} blob upload(s) failed. "
                f"First error: {errors[0]}"
            )

    def close(self):
        if not self._closed:
            self.drain()
            self._pool.shutdown(wait=True)
            self._closed = True
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/test_blob_sink.py::TestBackgroundBlobSink -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/zodb_pgjsonb/blob_sink.py tests/test_blob_sink.py
git commit -m "feat: add BackgroundBlobSink for decoupled S3 uploads

Background thread pool (default 16 workers) uploads blobs
independently from PG workers. drain() at end collects errors.
Temp files cleaned up after each successful upload."
```

---

### Task 3: DeferredBlobSink

**Files:**
- Modify: `zodb-pgjsonb/src/zodb_pgjsonb/blob_sink.py`
- Modify: `zodb-pgjsonb/tests/test_blob_sink.py`

- [ ] **Step 1: Write failing tests for DeferredBlobSink**

```python
# Add to tests/test_blob_sink.py
from zodb_pgjsonb.blob_sink import DeferredBlobSink


class TestDeferredBlobSink:
    def test_submit_writes_manifest_line(self, tmp_path):
        manifest = tmp_path / "manifest.tsv"
        sink = DeferredBlobSink(str(manifest))
        blob = tmp_path / "test.blob"
        blob.write_bytes(b"data")

        sink.submit(str(blob), "blobs/1/2.blob", 42, 4)
        sink.close()

        lines = manifest.read_text().strip().split("\n")
        assert len(lines) == 1
        parts = lines[0].split("\t")
        assert parts[0] == str(blob)
        assert parts[1] == "blobs/1/2.blob"
        assert parts[2] == "42"
        assert parts[3] == "4"

    def test_submit_does_not_upload(self, tmp_path):
        """No S3 operations should happen."""
        manifest = tmp_path / "manifest.tsv"
        sink = DeferredBlobSink(str(manifest))
        blob = tmp_path / "test.blob"
        blob.write_bytes(b"data")

        sink.submit(str(blob), "blobs/key.blob", 1, 4)
        sink.close()

        # Blob file should still exist (not deleted)
        assert blob.exists()

    def test_submit_preserves_temp_files(self, tmp_path):
        """DeferredBlobSink must NOT delete temp files (needed for later upload)."""
        manifest = tmp_path / "manifest.tsv"
        sink = DeferredBlobSink(str(manifest))
        blob = tmp_path / "test.blob"
        blob.write_bytes(b"data")

        sink.submit(str(blob), "blobs/key.blob", 1, 4, cleanup_path=str(blob))
        sink.close()

        assert blob.exists()

    def test_multiple_submits(self, tmp_path):
        manifest = tmp_path / "manifest.tsv"
        sink = DeferredBlobSink(str(manifest))

        for i in range(5):
            blob = tmp_path / f"blob{i}"
            blob.write_bytes(b"data")
            sink.submit(str(blob), f"blobs/{i}.blob", i, 4)

        sink.close()

        lines = manifest.read_text().strip().split("\n")
        assert len(lines) == 5

    def test_drain_is_noop(self, tmp_path):
        manifest = tmp_path / "manifest.tsv"
        sink = DeferredBlobSink(str(manifest))
        sink.drain()
        sink.close()

    def test_close_reports_count(self, tmp_path, caplog):
        manifest = tmp_path / "manifest.tsv"
        sink = DeferredBlobSink(str(manifest))
        blob = tmp_path / "test.blob"
        blob.write_bytes(b"data")

        sink.submit(str(blob), "blobs/key.blob", 1, 4)

        import logging
        with caplog.at_level(logging.INFO):
            sink.close()

        assert "1 deferred blob" in caplog.text
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/test_blob_sink.py::TestDeferredBlobSink -v`
Expected: ImportError

- [ ] **Step 3: Implement DeferredBlobSink**

Add to `src/zodb_pgjsonb/blob_sink.py`:

```python
import threading


class DeferredBlobSink:
    """Write blob upload tasks to a manifest file for later processing.

    No S3 uploads happen during the migration. The manifest is a TSV
    file with columns: blob_path, s3_key, zoid, size.

    Temp files are intentionally preserved (not deleted) because they
    are needed by the upload tool that processes the manifest later.
    """

    def __init__(self, manifest_path):
        self._path = manifest_path
        self._file = open(manifest_path, "a")  # noqa: SIM115
        self._lock = threading.Lock()
        self._count = 0

    def submit(self, blob_path, s3_key, zoid, size, cleanup_path=None):
        # Intentionally ignore cleanup_path — temp files must survive.
        with self._lock:
            self._file.write(f"{blob_path}\t{s3_key}\t{zoid}\t{size}\n")
            self._count += 1

    def drain(self):
        pass

    def close(self):
        self._file.close()
        if self._count:
            logger.info(
                "%d deferred blob upload(s) written to %s",
                self._count,
                self._path,
            )
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/test_blob_sink.py::TestDeferredBlobSink -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/zodb_pgjsonb/blob_sink.py tests/test_blob_sink.py
git commit -m "feat: add DeferredBlobSink for manifest-based deferred upload

Writes blob upload tasks to a TSV manifest file. No S3 operations
during migration. Temp files preserved for later upload tool."
```

---

### Task 4: Wire BlobSink into storage.py

This task modifies the internal call chain: `_batch_write_blobs` → `_write_prepared_transaction` → `_write_worker` → `_copyTransactionsFrom_parallel` → `copyTransactionsFrom`.

**Files:**
- Modify: `zodb-pgjsonb/src/zodb_pgjsonb/storage.py`

- [ ] **Step 1: Modify `_batch_write_blobs` to accept `blob_sink`**

Replace the `s3_client` parameter with `blob_sink`. Replace the `_upload_s3_blobs()` call with `blob_sink.submit()` calls. Separate temp file cleanup: PG bytea temps deleted immediately, S3 temps delegated to sink.

Change the function signature from:
```python
def _batch_write_blobs(cur, blobs, tid_int, history_preserving=False,
                       s3_client=None, blob_threshold=102_400):
```
to:
```python
def _batch_write_blobs(cur, blobs, tid_int, history_preserving=False,
                       blob_sink=None, blob_threshold=102_400):
```

Replace the blob classification and upload logic. Key changes:

```python
    # In the classification loop, track PG and S3 temp paths separately:
    pg_temp_paths = []

    for blob_entry in blobs:
        if len(blob_entry) == 3:
            zoid, blob_path, is_temp = blob_entry
        else:
            zoid, blob_path = blob_entry
            is_temp = True
        size = os.path.getsize(blob_path)
        if blob_sink is not None and size >= blob_threshold:
            s3_key = f"blobs/{zoid:016x}/{tid_int:016x}.blob"
            s3_uploads.append((blob_path, s3_key, zoid, size, blob_path if is_temp else None))
            s3_params.append((zoid, tid_int, size, s3_key))
        else:
            with open(blob_path, "rb") as f:
                blob_data = f.read()
            pg_params.append((zoid, tid_int, size, blob_data))
            if is_temp:
                pg_temp_paths.append(blob_path)

    # Submit S3 uploads to sink (may be async)
    for blob_path, s3_key, zoid, size, cleanup in s3_uploads:
        blob_sink.submit(blob_path, s3_key, zoid, size, cleanup_path=cleanup)

    # Clean up PG bytea temp files (data already in memory)
    for path in pg_temp_paths:
        with contextlib.suppress(OSError):
            os.unlink(path)

    # Batch insert PG rows (same as before)
    ...
```

- [ ] **Step 2: Update `_write_prepared_transaction` signature**

Change `s3_client=None` to `blob_sink=None` and pass through:

```python
def _write_prepared_transaction(
    conn, txn_data, history_preserving, extra_columns, processors,
    blob_sink=None, blob_threshold=102_400, idempotent=False,
):
    ...
            _batch_write_blobs(
                cur,
                txn_data["blobs"],
                tid_int,
                history_preserving,
                blob_sink=blob_sink,
                blob_threshold=blob_threshold,
            )
    ...
```

- [ ] **Step 3: Update `_write_worker` closure**

In `_copyTransactionsFrom_parallel`, the `_write_worker` closure currently captures `self._s3_client`. Change it to capture `blob_sink`:

```python
        def _write_worker(txn_data):
            ...
                _write_prepared_transaction(
                    conn, txn_data, hp, extra_columns, processors,
                    blob_sink=blob_sink,
                    blob_threshold=self._blob_threshold,
                    idempotent=idempotent,
                )
            ...
```

- [ ] **Step 4: Create blob_sink in `_copyTransactionsFrom_parallel`**

After the watermark setup, before the worker pool, create the sink:

```python
        from zodb_pgjsonb.blob_sink import BackgroundBlobSink
        from zodb_pgjsonb.blob_sink import DeferredBlobSink
        from zodb_pgjsonb.blob_sink import InlineBlobSink

        # Create blob sink based on mode
        if blob_mode == "background" and self._s3_client is not None:
            blob_sink = BackgroundBlobSink(self._s3_client)
        elif isinstance(blob_mode, str) and blob_mode.startswith("deferred:"):
            manifest_path = blob_mode.split(":", 1)[1]
            blob_sink = DeferredBlobSink(manifest_path)
        elif self._s3_client is not None:
            blob_sink = InlineBlobSink(self._s3_client)
        else:
            blob_sink = None
```

At the end (success path), after draining workers:

```python
        # Drain blob sink (wait for background S3 uploads)
        if blob_sink is not None:
            blob_sink.close()
```

In the error path:

```python
        except BaseException:
            if blob_sink is not None:
                with contextlib.suppress(Exception):
                    blob_sink.close()
            ...
```

- [ ] **Step 5: Add `blob_mode` parameter to `copyTransactionsFrom`**

```python
    def copyTransactionsFrom(self, other, workers=1, start_tid=None,
                             blob_mode="inline"):
        if workers > 1:
            return self._copyTransactionsFrom_parallel(
                other, workers, start_tid=start_tid, blob_mode=blob_mode,
            )
        return self._copyTransactionsFrom_sequential(other, start_tid=start_tid)
```

And add `blob_mode` parameter to `_copyTransactionsFrom_parallel`:

```python
    def _copyTransactionsFrom_parallel(self, other, num_workers,
                                       start_tid=None, blob_mode="inline"):
```

- [ ] **Step 6: Remove `_upload_s3_blobs` function**

The standalone `_upload_s3_blobs()` function in storage.py is no longer called. Remove it along with the module-level constants `_S3_MAX_WORKERS`, `_S3_UPLOAD_MAX_RETRIES`, `_S3_UPLOAD_RETRY_BASE_DELAY` (now in blob_sink.py).

- [ ] **Step 7: Run the full test suite**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ -v --ignore=tests/test_conformance.py`
Expected: all tests PASS (the existing blob tests exercise the InlineBlobSink path transparently)

- [ ] **Step 8: Commit**

```bash
git add src/zodb_pgjsonb/storage.py src/zodb_pgjsonb/blob_sink.py
git commit -m "feat: wire BlobSink into parallel copy pipeline

Replace direct _upload_s3_blobs() calls with blob_sink.submit().
Add blob_mode parameter to copyTransactionsFrom: 'inline' (default),
'background', or 'deferred:/path/to/manifest.tsv'."
```

---

### Task 5: CLI flags in zodb-convert

**Files:**
- Modify: `zodb-convert/src/zodb_convert/cli.py`
- Modify: `zodb-convert/src/zodb_convert/copier.py`

- [ ] **Step 1: Add CLI flags to argument parser**

In `cli.py`, in the `parse_args` function, add to the `behavior_group`:

```python
    behavior_group.add_argument(
        "--background-blobs",
        action="store_true",
        help=(
            "Upload blobs to S3 in a background thread pool, decoupled "
            "from PG writes. Faster for large migrations. Only effective "
            "with parallel workers (-w)."
        ),
    )
    behavior_group.add_argument(
        "--deferred-blobs",
        metavar="PATH",
        help=(
            "Write blob upload tasks to a manifest file instead of "
            "uploading to S3. Use --upload-blobs to process later. "
            "Only effective with parallel workers (-w)."
        ),
    )
```

- [ ] **Step 2: Compute `blob_mode` in `main()` and pass to `copy_transactions`**

In `main()`, after parsing args:

```python
    blob_mode = "inline"
    if args.background_blobs:
        blob_mode = "background"
    elif args.deferred_blobs:
        blob_mode = f"deferred:{args.deferred_blobs}"
```

Pass to `copy_transactions`:

```python
    txn_count, obj_count, blob_count = copy_transactions(
        source, destination,
        start_tid=start_tid,
        dry_run=args.dry_run,
        progress=progress,
        workers=args.workers,
        blob_mode=blob_mode,
    )
```

- [ ] **Step 3: Thread `blob_mode` through copier.py**

In `copy_transactions`:

```python
def copy_transactions(
    source, destination, start_tid=None, dry_run=False,
    progress=None, workers=1, blob_mode="inline",
):
```

Pass to `_try_parallel_delegation`:

```python
    if workers > 1 and not dry_run:
        result = _try_parallel_delegation(
            source, destination, workers, start_tid, blob_mode,
        )
```

In `_try_parallel_delegation`:

```python
def _try_parallel_delegation(source, destination, workers,
                             start_tid=None, blob_mode="inline"):
    ...
    kwargs = {"workers": workers}
    if start_tid is not None:
        kwargs["start_tid"] = start_tid
    if blob_mode != "inline":
        kwargs["blob_mode"] = blob_mode
    ...
```

- [ ] **Step 4: Run zodb-convert tests**

Run: `.venv/bin/python -m pytest tests/ -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/zodb_convert/cli.py src/zodb_convert/copier.py
git commit -m "feat: add --background-blobs and --deferred-blobs CLI flags

Pass blob_mode through to destination.copyTransactionsFrom() for
decoupled S3 uploads during parallel migration."
```

---

### Task 6: Manifest upload tool (`--upload-blobs`)

**Files:**
- Create: `zodb-convert/src/zodb_convert/manifest.py`
- Modify: `zodb-convert/src/zodb_convert/cli.py`

- [ ] **Step 1: Write failing test for manifest upload**

```python
# tests/test_manifest.py
import os
import pytest
from unittest.mock import MagicMock

from zodb_convert.manifest import upload_from_manifest


class TestUploadFromManifest:
    def test_uploads_all_entries(self, tmp_path):
        s3 = MagicMock()
        manifest = tmp_path / "manifest.tsv"

        # Create fake blob files and manifest
        entries = []
        for i in range(3):
            blob = tmp_path / f"blob{i}"
            blob.write_bytes(f"data{i}".encode())
            entries.append(f"{blob}\tblobs/{i}.blob\t{i}\t5")
        manifest.write_text("\n".join(entries) + "\n")

        stats = upload_from_manifest(str(manifest), s3, workers=2)

        assert s3.upload_file.call_count == 3
        assert stats["uploaded"] == 3
        assert stats["failed"] == 0

    def test_cleans_temp_files_after_upload(self, tmp_path):
        s3 = MagicMock()
        manifest = tmp_path / "manifest.tsv"
        blob = tmp_path / "blob0"
        blob.write_bytes(b"data")
        manifest.write_text(f"{blob}\tblobs/0.blob\t0\t4\n")

        upload_from_manifest(str(manifest), s3, workers=1, cleanup=True)

        assert not blob.exists()

    def test_retries_and_reports_failures(self, tmp_path):
        s3 = MagicMock()
        s3.upload_file.side_effect = Exception("permanent")
        manifest = tmp_path / "manifest.tsv"
        blob = tmp_path / "blob0"
        blob.write_bytes(b"data")
        manifest.write_text(f"{blob}\tblobs/0.blob\t0\t4\n")

        stats = upload_from_manifest(
            str(manifest), s3, workers=1,
            max_retries=1, retry_base_delay=0,
        )

        assert stats["failed"] == 1
        assert stats["uploaded"] == 0

    def test_skips_missing_files(self, tmp_path):
        s3 = MagicMock()
        manifest = tmp_path / "manifest.tsv"
        manifest.write_text("/nonexistent/blob\tblobs/0.blob\t0\t4\n")

        stats = upload_from_manifest(str(manifest), s3, workers=1)

        assert stats["skipped"] == 1
        assert s3.upload_file.call_count == 0
```

- [ ] **Step 2: Implement manifest upload tool**

```python
# src/zodb_convert/manifest.py
"""Upload deferred blobs from a manifest file."""
import contextlib
import logging
import os
import time
from concurrent.futures import as_completed
from concurrent.futures import ThreadPoolExecutor


logger = logging.getLogger(__name__)

_DEFAULT_MAX_RETRIES = 3
_DEFAULT_RETRY_BASE_DELAY = 2.0


def upload_from_manifest(
    manifest_path, s3_client, workers=8,
    max_retries=_DEFAULT_MAX_RETRIES,
    retry_base_delay=_DEFAULT_RETRY_BASE_DELAY,
    cleanup=False,
):
    """Read manifest TSV and upload blobs to S3.

    Returns dict with counts: uploaded, failed, skipped.
    """
    entries = []
    with open(manifest_path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            parts = line.split("\t")
            if len(parts) != 4:
                logger.warning("Skipping malformed manifest line: %s", line)
                continue
            blob_path, s3_key, zoid_str, size_str = parts
            entries.append((blob_path, s3_key, int(zoid_str), int(size_str)))

    logger.info("Manifest: %d blob(s) to upload", len(entries))

    uploaded = 0
    failed = 0
    skipped = 0

    def _upload_one(blob_path, s3_key, zoid, size):
        if not os.path.exists(blob_path):
            logger.warning(
                "Blob file missing, skipping: %s (oid=0x%016x)", blob_path, zoid
            )
            return "skipped"
        last_exc = None
        for attempt in range(max_retries):
            try:
                s3_client.upload_file(blob_path, s3_key)
                if cleanup:
                    with contextlib.suppress(OSError):
                        os.unlink(blob_path)
                return "uploaded"
            except Exception as exc:
                last_exc = exc
                if attempt < max_retries - 1:
                    delay = retry_base_delay * (2 ** attempt)
                    logger.warning(
                        "Upload oid=0x%016x attempt %d/%d failed (%s), "
                        "retrying in %.0fs ...",
                        zoid, attempt + 1, max_retries, exc, delay,
                    )
                    time.sleep(delay)
        logger.error(
            "Upload oid=0x%016x FAILED after %d attempts: %s",
            zoid, max_retries, last_exc,
        )
        return "failed"

    t0 = time.time()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            pool.submit(_upload_one, *entry): entry[1]
            for entry in entries
        }
        for fut in as_completed(futures):
            result = fut.result()
            if result == "uploaded":
                uploaded += 1
            elif result == "failed":
                failed += 1
            elif result == "skipped":
                skipped += 1

    elapsed = time.time() - t0
    logger.info(
        "Manifest upload complete: %d uploaded, %d failed, %d skipped (%.1fs)",
        uploaded, failed, skipped, elapsed,
    )
    return {"uploaded": uploaded, "failed": failed, "skipped": skipped}
```

- [ ] **Step 3: Add `--upload-blobs` flag to CLI**

In `cli.py`, add a mutually exclusive mode — either the normal config file argument or the `--upload-blobs` flag:

```python
    parser.add_argument(
        "--upload-blobs",
        metavar="MANIFEST",
        help=(
            "Upload deferred blobs from a manifest file (created by "
            "--deferred-blobs). Requires --dest-zope-conf or --dest-db "
            "for S3 credentials."
        ),
    )
```

In `main()`, before the normal conversion flow:

```python
    if args.upload_blobs:
        from zodb_convert.manifest import upload_from_manifest

        # Need destination storage for S3 client access
        destination = open_destination(args)
        s3_client = getattr(destination, "_s3_client", None)
        if s3_client is None:
            log.error("Destination storage has no S3 client configured")
            return 1
        stats = upload_from_manifest(
            args.upload_blobs, s3_client,
            workers=args.workers or 8,
        )
        if stats["failed"]:
            log.error("%d blob upload(s) failed", stats["failed"])
            return 1
        return 0
```

- [ ] **Step 4: Run tests**

Run: `.venv/bin/python -m pytest tests/test_manifest.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/zodb_convert/manifest.py src/zodb_convert/cli.py tests/test_manifest.py
git commit -m "feat: add --upload-blobs for processing deferred blob manifests

Reads a TSV manifest (from --deferred-blobs) and uploads blobs
to S3 with parallel workers and retry logic."
```

---

### Task 7: Update documentation

**Files:**
- Modify: `zodb-pgjsonb/CHANGES.md`
- Modify: `zodb-pgjsonb/docs/sources/how-to/migrate-with-zodbconvert.md`
- Modify: `zodb-pgjsonb/docs/sources/reference/storage-api.md`
- Modify: `zodb-convert/CHANGES.md`
- Modify: `zodb-convert/README.md`

- [ ] **Step 1: Add changelog entry to zodb-pgjsonb**

Add at the top of `CHANGES.md` (or under the current unreleased section):

```markdown
- Add `blob_mode` parameter to `copyTransactionsFrom()` for decoupled S3 blob
  uploads during parallel migration. Three modes: `"inline"` (default, current
  behavior), `"background"` (S3 uploads in a background thread pool, PG writes
  continue independently), and `"deferred:<manifest_path>"` (write manifest file
  for later upload). Background mode significantly improves throughput when S3
  latency is the bottleneck.
```

- [ ] **Step 2: Add "Faster blob migration" section to migrate-with-zodbconvert.md**

In `docs/sources/how-to/migrate-with-zodbconvert.md`, add after the "Migrate blobs"
section (before "Verify the migration"):

````markdown
## Faster blob migration with S3

When migrating large databases with many blobs to S3-backed storage, S3 upload
latency can be the bottleneck. Two modes decouple S3 uploads from PostgreSQL writes:

### Background mode (recommended)

Uploads blobs to S3 in a background thread pool while PostgreSQL writes continue
independently:

```bash
zodb-convert -w 8 --background-blobs migrate.cfg
```

PostgreSQL throughput is no longer gated by S3 latency. All uploads complete before
the migration finishes. If any upload fails (after retries), the migration aborts.

### Deferred mode

Skips S3 uploads entirely during migration, writing a manifest file instead.
Upload blobs later in a separate step:

```bash
# Step 1: Fast PG-only migration
zodb-convert -w 8 --deferred-blobs /tmp/blob-manifest.tsv migrate.cfg

# Step 2: Upload blobs from manifest
zodb-convert --upload-blobs /tmp/blob-manifest.tsv --dest-zope-conf zope.conf -w 16
```

This is useful when S3 is temporarily unavailable or when you want to run the
PG import at maximum speed and handle S3 as a separate operational step.

**Note:** Temp blob files are preserved during deferred mode (they are needed for
the upload step). Ensure the staging directory has sufficient disk space.

### Python API

```python
# Background mode
dest.copyTransactionsFrom(source, workers=4, blob_mode="background")

# Deferred mode
dest.copyTransactionsFrom(source, workers=4, blob_mode="deferred:/tmp/manifest.tsv")
```
````

- [ ] **Step 3: Document `blob_mode` in storage-api.md**

In `docs/sources/reference/storage-api.md`, find the `copyTransactionsFrom` section
(or add one if missing) and document the new parameter:

````markdown
`copyTransactionsFrom(other, workers=1, start_tid=None, blob_mode="inline")`
: Copy all transactions from another storage.

  **Parameters:**
  - `other` — source storage (must implement `IStorageIteration`)
  - `workers` — number of parallel writer threads (default: 1 = sequential)
  - `start_tid` — resume from this TID (bytes, optional)
  - `blob_mode` — S3 blob upload strategy:
    - `"inline"` (default) — upload in worker threads (blocking)
    - `"background"` — upload via background thread pool (PG writes continue)
    - `"deferred:/path/to/manifest.tsv"` — write manifest, upload later
````

- [ ] **Step 4: Add changelog entry to zodb-convert**

Add at the top of `CHANGES.md` (or under the current unreleased section):

```markdown
- Add `--background-blobs` flag: upload blobs to S3 in a background thread pool,
  decoupled from PG writes. Significantly faster for large migrations where S3
  latency is the bottleneck. Only effective with parallel workers (`-w`).
- Add `--deferred-blobs PATH` flag: write blob upload tasks to a manifest file
  instead of uploading to S3 during migration. Process the manifest later with
  `--upload-blobs`.
- Add `--upload-blobs MANIFEST` flag: upload deferred blobs from a manifest file
  (created by `--deferred-blobs`) with parallel workers and retry logic.
```

- [ ] **Step 5: Update zodb-convert README.md Options section**

In the `### Options` section of `README.md`, add the new flags:

```markdown
### Options

- `--dry-run` — show what would be copied without making changes
- `--incremental` — resume from the last transaction in the destination
- `-w N` / `--workers N` — number of parallel writer threads (default: 1)
- `--background-blobs` — upload blobs to S3 in a background thread pool,
  decoupled from PG writes (faster for large migrations)
- `--deferred-blobs PATH` — write blob upload tasks to a manifest file
  instead of uploading during migration
- `--upload-blobs MANIFEST` — upload deferred blobs from a manifest file
  (created by `--deferred-blobs`)
- `-v` / `--verbose` — increase verbosity (`-v` for INFO, `-vv` for DEBUG)
```

- [ ] **Step 6: Commit**

```bash
git add CHANGES.md README.md docs/
git commit -m "docs: document decoupled blob upload modes

Add migration how-to section for --background-blobs and --deferred-blobs,
document blob_mode parameter in storage API reference, update zodb-convert
README and changelogs for both packages."
```

---

## Summary of changes

| Package | File | Change |
|---------|------|--------|
| zodb-pgjsonb | `blob_sink.py` (new) | BlobSink protocol, InlineBlobSink, BackgroundBlobSink, DeferredBlobSink |
| zodb-pgjsonb | `storage.py` | Wire blob_sink through call chain, add `blob_mode` param, remove `_upload_s3_blobs` |
| zodb-pgjsonb | `test_blob_sink.py` (new) | 17 unit tests for all three sink types |
| zodb-convert | `cli.py` | `--background-blobs`, `--deferred-blobs`, `--upload-blobs` flags |
| zodb-convert | `copier.py` | Thread `blob_mode` through delegation |
| zodb-convert | `manifest.py` (new) | Manifest upload tool |
| zodb-convert | `test_manifest.py` (new) | 4 tests for manifest upload |
| zodb-pgjsonb | `CHANGES.md` | Changelog entry for `blob_mode` parameter |
| zodb-pgjsonb | `migrate-with-zodbconvert.md` | "Faster blob migration with S3" how-to section |
| zodb-pgjsonb | `storage-api.md` | `blob_mode` parameter on `copyTransactionsFrom` |
| zodb-convert | `CHANGES.md` | Changelog entries for new flags |
| zodb-convert | `README.md` | New flags in Options section |

## CLI Usage

```bash
# Current behavior (default)
zodb-convert config.conf -w 8

# Background uploads — PG writes decoupled from S3
zodb-convert config.conf -w 8 --background-blobs

# Deferred uploads — PG only, upload later
zodb-convert config.conf -w 8 --deferred-blobs /tmp/blob-manifest.tsv

# Upload deferred blobs
zodb-convert --upload-blobs /tmp/blob-manifest.tsv --dest-zope-conf zope.conf -w 16
```
