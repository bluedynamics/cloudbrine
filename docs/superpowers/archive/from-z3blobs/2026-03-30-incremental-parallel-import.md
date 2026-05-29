# Incremental Parallel Import Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Enable `zodb-convert --incremental -w 8` to resume parallel imports safely after interruption, using a PostgreSQL watermark to track contiguous commit progress.

**Architecture:** The watermark is an on-demand single-row PG table (`migration_watermark`) managed by the parallel copy path. The main thread advances it as worker futures complete in dispatch order. On resume, iteration starts from the watermark (not `lastTransaction()`). `ON CONFLICT (tid) DO NOTHING` on `transaction_log` makes re-processing already-committed TIDs idempotent — `object_state` and `blob_state` already use upsert.

**Tech Stack:** Python 3.12+, psycopg 3, ZODB, PostgreSQL 17

**Spec:** `docs/superpowers/specs/2026-03-30-incremental-parallel-import-design.md`

---

## File Map

### zodb-pgjsonb

| Action | File | Responsibility |
|--------|------|----------------|
| Modify | `src/zodb_pgjsonb/storage.py` | `copyTransactionsFrom` API, parallel loop watermark, `_write_txn_log` idempotent mode |
| Create | `tests/test_incremental_parallel.py` | All watermark + incremental parallel tests |

### zodb-convert

| Action | File | Responsibility |
|--------|------|----------------|
| Modify | `src/zodb_convert/copier.py` | Remove `start_tid is None` guard, pass `start_tid` through delegation |
| Modify | `tests/test_copier.py` | Update delegation tests |

---

## Task 1: Add `idempotent` mode to `_write_txn_log`

The only INSERT that lacks conflict handling. `_batch_write_objects` and `_batch_write_blobs` already use upsert.

**Files:**
- Modify: `sources/zodb-pgjsonb/src/zodb_pgjsonb/storage.py:2485-2492`
- Test: `sources/zodb-pgjsonb/tests/test_incremental_parallel.py`

- [ ] **Step 1: Write failing test for idempotent txn log insert**

Create `sources/zodb-pgjsonb/tests/test_incremental_parallel.py`:

```python
"""Tests for incremental parallel import with watermark.

Requires PostgreSQL on localhost:5433.
"""

from tests.conftest import clean_db
from tests.conftest import DSN
from zodb_pgjsonb.storage import _write_txn_log

import psycopg
import pytest


class TestIdempotentWriteTxnLog:
    """_write_txn_log with idempotent=True skips duplicates."""

    @pytest.fixture(autouse=True)
    def setup_db(self):
        clean_db()
        from zodb_pgjsonb.schema import install_schema

        conn = psycopg.connect(DSN, autocommit=False)
        install_schema(conn)
        conn.close()

    def test_duplicate_tid_raises_without_idempotent(self):
        conn = psycopg.connect(DSN, autocommit=True)
        conn.execute("BEGIN")
        with conn.cursor() as cur:
            _write_txn_log(cur, 1, "user", "desc", {})
        conn.execute("COMMIT")
        conn.execute("BEGIN")
        with conn.cursor() as cur:
            with pytest.raises(psycopg.errors.UniqueViolation):
                _write_txn_log(cur, 1, "user", "desc", {})
        conn.execute("ROLLBACK")
        conn.close()

    def test_duplicate_tid_skipped_with_idempotent(self):
        conn = psycopg.connect(DSN, autocommit=True)
        conn.execute("BEGIN")
        with conn.cursor() as cur:
            _write_txn_log(cur, 1, "user", "desc", {})
        conn.execute("COMMIT")
        conn.execute("BEGIN")
        with conn.cursor() as cur:
            _write_txn_log(cur, 1, "user", "desc", {}, idempotent=True)
        conn.execute("COMMIT")
        # Verify only one row
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM transaction_log WHERE tid = 1")
            assert cur.fetchone()[0] == 1
        conn.close()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd sources/zodb-pgjsonb && python -m pytest tests/test_incremental_parallel.py::TestIdempotentWriteTxnLog -v`

Expected: `test_duplicate_tid_raises_without_idempotent` passes (current behavior), `test_duplicate_tid_skipped_with_idempotent` fails with `TypeError` (no `idempotent` parameter).

- [ ] **Step 3: Add `idempotent` parameter to `_write_txn_log`**

In `sources/zodb-pgjsonb/src/zodb_pgjsonb/storage.py`, modify `_write_txn_log`:

```python
def _write_txn_log(cur, tid_int, user, desc, ext, idempotent=False):
    """Write a transaction log entry.

    When *idempotent* is True, silently skips if the TID already exists
    (used for resuming interrupted parallel imports).
    """
    conflict_clause = " ON CONFLICT (tid) DO NOTHING" if idempotent else ""
    cur.execute(
        "INSERT INTO transaction_log "
        "(tid, username, description, extension) "
        f"VALUES (%s, %s, %s, %s){conflict_clause}",
        (tid_int, user, desc, _serialize_extension(ext)),
    )
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd sources/zodb-pgjsonb && python -m pytest tests/test_incremental_parallel.py::TestIdempotentWriteTxnLog -v`

Expected: Both tests PASS.

- [ ] **Step 5: Commit**

```bash
cd sources/zodb-pgjsonb
git add tests/test_incremental_parallel.py src/zodb_pgjsonb/storage.py
git commit -m "feat: add idempotent mode to _write_txn_log for incremental resume"
```

---

## Task 2: Add `idempotent` parameter to `_write_prepared_transaction`

Thread the `idempotent` flag through so the parallel migration path can enable it.

**Files:**
- Modify: `sources/zodb-pgjsonb/src/zodb_pgjsonb/storage.py:2998-3048`
- Test: `sources/zodb-pgjsonb/tests/test_incremental_parallel.py`

- [ ] **Step 1: Write failing test for idempotent prepared transaction**

Append to `tests/test_incremental_parallel.py`:

```python
from zodb_pgjsonb.storage import _write_prepared_transaction
from zodb_pgjsonb.storage import PGJsonbStorage


class TestIdempotentWritePreparedTransaction:
    """_write_prepared_transaction with idempotent=True handles duplicates."""

    @pytest.fixture(autouse=True)
    def setup_db(self):
        clean_db()

    def test_duplicate_transaction_succeeds_with_idempotent(self):
        """Writing the same transaction twice with idempotent=True does not error."""
        dest = PGJsonbStorage(DSN, pool_max_size=2)
        conn = dest._instance_pool.getconn()
        try:
            txn_data = {
                "tid": b"\x00" * 7 + b"\x01",
                "tid_int": 1,
                "user": "test",
                "description": "test txn",
                "extension": {},
                "objects": [
                    {
                        "zoid": 0,
                        "class_mod": "persistent.mapping",
                        "class_name": "PersistentMapping",
                        "state": {"@s": {}},
                        "state_size": 10,
                        "refs": [],
                    }
                ],
                "blobs": [],
            }
            _write_prepared_transaction(
                conn, txn_data, False, [], [], idempotent=False
            )
            # Write same transaction again — should not raise
            _write_prepared_transaction(
                conn, txn_data, False, [], [], idempotent=True
            )
            # Verify single transaction_log row
            with conn.cursor() as cur:
                cur.execute("SELECT count(*) FROM transaction_log WHERE tid = 1")
                assert cur.fetchone()[0] == 1
        finally:
            dest._instance_pool.putconn(conn)
            dest.close()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd sources/zodb-pgjsonb && python -m pytest tests/test_incremental_parallel.py::TestIdempotentWritePreparedTransaction -v`

Expected: FAIL with `TypeError: _write_prepared_transaction() got an unexpected keyword argument 'idempotent'`

- [ ] **Step 3: Add `idempotent` parameter to `_write_prepared_transaction`**

In `sources/zodb-pgjsonb/src/zodb_pgjsonb/storage.py`, modify `_write_prepared_transaction`:

```python
def _write_prepared_transaction(
    conn,
    txn_data,
    history_preserving,
    extra_columns,
    processors,
    s3_client=None,
    blob_threshold=102_400,
    idempotent=False,
):
    """Write a pre-decoded transaction directly to PG.

    Bypasses the TPC protocol and advisory lock — intended only for
    parallel migration where the caller guarantees OID ordering.

    When *idempotent* is True, duplicate transaction_log entries are
    silently skipped (for resuming interrupted parallel imports).
    object_state and blob_state already use upsert.

    *conn* must have ``autocommit=True`` (the default for pool conns).
    """
    tid_int = txn_data["tid_int"]

    conn.execute("BEGIN")
    try:
        with conn.cursor() as cur:
            _write_txn_log(
                cur,
                tid_int,
                txn_data["user"],
                txn_data["description"],
                txn_data["extension"],
                idempotent=idempotent,
            )
            _batch_write_objects(
                cur,
                txn_data["objects"],
                tid_int,
                history_preserving,
                extra_columns=extra_columns,
            )
            _batch_write_blobs(
                cur,
                txn_data["blobs"],
                tid_int,
                history_preserving,
                s3_client=s3_client,
                blob_threshold=blob_threshold,
            )
            for proc in processors:
                if hasattr(proc, "finalize"):
                    proc.finalize(cur)
        conn.execute("COMMIT")
    except BaseException:
        with contextlib.suppress(Exception):
            conn.execute("ROLLBACK")
        raise
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd sources/zodb-pgjsonb && python -m pytest tests/test_incremental_parallel.py -v`

Expected: All tests PASS.

- [ ] **Step 5: Commit**

```bash
cd sources/zodb-pgjsonb
git add src/zodb_pgjsonb/storage.py tests/test_incremental_parallel.py
git commit -m "feat: add idempotent param to _write_prepared_transaction"
```

---

## Task 3: Add `start_tid` to `copyTransactionsFrom` and sequential path

**Files:**
- Modify: `sources/zodb-pgjsonb/src/zodb_pgjsonb/storage.py:1115-1132, 1211-1218`
- Test: `sources/zodb-pgjsonb/tests/test_incremental_parallel.py`

- [ ] **Step 1: Write failing test for sequential start_tid**

Append to `tests/test_incremental_parallel.py`:

```python
from persistent.mapping import PersistentMapping
from ZODB.FileStorage import FileStorage
from ZODB.utils import p64
from ZODB.utils import u64

import os
import shutil
import tempfile
import transaction as txn_mod
import ZODB


class TestCopyTransactionsFromStartTid:
    """copyTransactionsFrom respects start_tid parameter."""

    @pytest.fixture
    def temp_dir(self):
        d = tempfile.mkdtemp()
        yield d
        shutil.rmtree(d)

    @pytest.fixture
    def source_with_5_txns(self, temp_dir):
        """FileStorage with 5 explicit transactions (+ 1 root = 6 total)."""
        fs_path = os.path.join(temp_dir, "source.fs")
        blob_dir = os.path.join(temp_dir, "blobs")
        os.makedirs(blob_dir)
        source = FileStorage(fs_path, blob_dir=blob_dir)
        db = ZODB.DB(source)
        conn = db.open()
        root = conn.root()
        for i in range(5):
            root[f"key{i}"] = PersistentMapping({"val": i})
            txn_mod.commit()
        conn.close()
        db.close()
        return FileStorage(fs_path, blob_dir=blob_dir, read_only=True)

    def test_sequential_start_tid(self, source_with_5_txns):
        """Sequential copy with start_tid skips earlier transactions."""
        clean_db()

        # Get the TID of the 3rd transaction (index 2, 0-based)
        tids = [txn.tid for txn in source_with_5_txns.iterator()]
        start_tid = tids[3]  # skip first 3

        dest = PGJsonbStorage(DSN, pool_max_size=2)
        dest.copyTransactionsFrom(source_with_5_txns, start_tid=start_tid)

        # Verify only transactions from start_tid onward were copied
        dest_conn = psycopg.connect(DSN)
        with dest_conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM transaction_log")
            count = cur.fetchone()[0]
        dest_conn.close()
        # tids[3:] = 3 transactions (index 3, 4, 5)
        assert count == len(tids) - 3

        dest.close()
        source_with_5_txns.close()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd sources/zodb-pgjsonb && python -m pytest tests/test_incremental_parallel.py::TestCopyTransactionsFromStartTid::test_sequential_start_tid -v`

Expected: FAIL with `TypeError: copyTransactionsFrom() got an unexpected keyword argument 'start_tid'`

- [ ] **Step 3: Add `start_tid` to `copyTransactionsFrom` and sequential path**

In `sources/zodb-pgjsonb/src/zodb_pgjsonb/storage.py`:

Modify `copyTransactionsFrom` (line ~1115):

```python
def copyTransactionsFrom(self, other, workers=1, start_tid=None):
    """Copy all transactions from another storage, including blobs.

    Overrides BaseStorage.copyTransactionsFrom to correctly handle
    blob records.  The default implementation only calls restore()
    and silently drops blob data.

    Blob files are copied (not moved) from the source storage so
    the source remains intact after migration.

    When *workers* > 1, uses parallel PG connections to write
    transactions concurrently.  The main thread handles source
    iteration and pickle decoding; worker threads handle PG writes.
    OID ordering is preserved by the main-thread orchestrator.

    When *start_tid* is set, iteration begins at that TID (for
    incremental / resumable imports).
    """
    if workers > 1:
        return self._copyTransactionsFrom_parallel(
            other, workers, start_tid=start_tid
        )
    return self._copyTransactionsFrom_sequential(other, start_tid=start_tid)
```

Modify `_copyTransactionsFrom_sequential` (line ~1211):

```python
def _copyTransactionsFrom_sequential(self, other, start_tid=None):
    """Sequential copy — one transaction at a time via TPC protocol."""
    begin_time = time.time()
    txnum = 0
    total_size = 0
    total_missing_blobs = 0
    logger.info("Copying transactions (sequential) ...")
    for txn_info in other.iterator(start=start_tid):
```

(Only the signature and `other.iterator()` call change — the rest of the method is unchanged.)

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd sources/zodb-pgjsonb && python -m pytest tests/test_incremental_parallel.py::TestCopyTransactionsFromStartTid -v`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
cd sources/zodb-pgjsonb
git add src/zodb_pgjsonb/storage.py tests/test_incremental_parallel.py
git commit -m "feat: add start_tid parameter to copyTransactionsFrom"
```

---

## Task 4: Watermark table lifecycle in the parallel path

Create/read/advance/drop the `migration_watermark` table. This is the core of the feature.

**Files:**
- Modify: `sources/zodb-pgjsonb/src/zodb_pgjsonb/storage.py:1292-1570`
- Test: `sources/zodb-pgjsonb/tests/test_incremental_parallel.py`

- [ ] **Step 1: Write failing test for watermark lifecycle**

Append to `tests/test_incremental_parallel.py`:

```python
class TestWatermarkLifecycle:
    """migration_watermark table is created, advanced, and dropped."""

    @pytest.fixture
    def temp_dir(self):
        d = tempfile.mkdtemp()
        yield d
        shutil.rmtree(d)

    @pytest.fixture
    def source_with_5_txns(self, temp_dir):
        fs_path = os.path.join(temp_dir, "source.fs")
        blob_dir = os.path.join(temp_dir, "blobs")
        os.makedirs(blob_dir)
        source = FileStorage(fs_path, blob_dir=blob_dir)
        db = ZODB.DB(source)
        conn = db.open()
        root = conn.root()
        for i in range(5):
            root[f"key{i}"] = PersistentMapping({"val": i})
            txn_mod.commit()
        conn.close()
        db.close()
        return FileStorage(fs_path, blob_dir=blob_dir, read_only=True)

    def test_watermark_dropped_after_success(self, source_with_5_txns):
        """Watermark table is dropped after successful parallel copy."""
        clean_db()
        dest = PGJsonbStorage(DSN, pool_max_size=4)
        dest.copyTransactionsFrom(source_with_5_txns, workers=2)

        # Watermark table should not exist after clean completion
        conn = psycopg.connect(DSN)
        with conn.cursor() as cur:
            cur.execute(
                "SELECT to_regclass('migration_watermark') IS NOT NULL"
            )
            exists = cur.fetchone()[0]
        conn.close()
        assert exists is False

        dest.close()
        source_with_5_txns.close()

    def test_watermark_survives_interruption(self, source_with_5_txns):
        """Watermark table persists when copy is interrupted."""
        clean_db()
        dest = PGJsonbStorage(DSN, pool_max_size=4)

        # Monkey-patch to raise after 2 transactions are committed
        original_write = _write_prepared_transaction
        call_count = 0

        def _interrupt_after_2(*args, **kwargs):
            nonlocal call_count
            original_write(*args, **kwargs)
            call_count += 1
            if call_count >= 2:
                raise KeyboardInterrupt("simulated interruption")

        import zodb_pgjsonb.storage as storage_mod

        storage_mod._write_prepared_transaction = _interrupt_after_2
        try:
            with pytest.raises(KeyboardInterrupt):
                dest.copyTransactionsFrom(source_with_5_txns, workers=1)
        finally:
            storage_mod._write_prepared_transaction = original_write

        # Watermark table should exist with a valid TID
        conn = psycopg.connect(DSN)
        with conn.cursor() as cur:
            cur.execute(
                "SELECT tid FROM migration_watermark WHERE id = TRUE"
            )
            row = cur.fetchone()
        conn.close()
        assert row is not None
        assert row[0] > 0

        dest.close()
        source_with_5_txns.close()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd sources/zodb-pgjsonb && python -m pytest tests/test_incremental_parallel.py::TestWatermarkLifecycle -v`

Expected: Both FAIL — no `migration_watermark` table logic exists yet.

- [ ] **Step 3: Implement watermark in `_copyTransactionsFrom_parallel`**

In `sources/zodb-pgjsonb/src/zodb_pgjsonb/storage.py`, modify `_copyTransactionsFrom_parallel`. The changes are:

1. Accept `start_tid=None` parameter.
2. At the start: create watermark table, read existing watermark if resuming.
3. Track `(tid_int, future)` pairs in a `dispatched` list.
4. After each dispatch + after blocking waits: advance watermark.
5. Pass `idempotent=True` to workers when resuming.
6. Drop watermark table on success.

Replace the method signature and add watermark setup before the executor:

```python
def _copyTransactionsFrom_parallel(self, other, num_workers, start_tid=None):
    """Parallel copy — N worker threads write to PG concurrently.

    The main thread reads from the source storage, decodes pickles,
    and dispatches pre-decoded transaction dicts to worker threads.
    OID ordering is guaranteed: if a transaction touches an OID that
    is still being written by a worker, the main thread waits for
    that worker to finish before dispatching.

    When *start_tid* is set, resumes from that TID. A migration_watermark
    table tracks the highest contiguous committed TID for safe resume
    after interruption.
    """
    from concurrent.futures import ThreadPoolExecutor
    from concurrent.futures import wait as futures_wait

    begin_time = time.time()

    pool_max = self._instance_pool.max_size
    if num_workers > pool_max:
        logger.warning(
            "Requested %d workers but pool_max_size is %d. Using %d workers.",
            num_workers,
            pool_max,
            pool_max,
        )
        num_workers = pool_max

    # Total OIDs for progress % (O(1) for FileStorage).
    total_oids = 0
    with contextlib.suppress(TypeError):
        total_oids = len(other)

    # ── Watermark setup ──────────────────────────────────────────
    idempotent = start_tid is not None
    wm_conn = self._instance_pool.getconn()
    try:
        wm_conn.execute(
            "CREATE TABLE IF NOT EXISTS migration_watermark ("
            "  id BOOLEAN PRIMARY KEY DEFAULT TRUE CHECK (id),"
            "  tid BIGINT NOT NULL"
            ")"
        )
        # Read existing watermark (from interrupted previous run)
        with wm_conn.cursor() as cur:
            cur.execute("SELECT tid FROM migration_watermark WHERE id = TRUE")
            row = cur.fetchone()
        if row is not None and start_tid is not None:
            watermark_tid = row[0]
            effective_start_int = min(u64(start_tid), watermark_tid + 1)
            effective_start = p64(effective_start_int)
            logger.info(
                "Resuming from watermark TID 0x%016x (start_tid=0x%016x, "
                "effective=0x%016x)",
                watermark_tid,
                u64(start_tid),
                effective_start_int,
            )
        elif start_tid is not None:
            effective_start = start_tid
            logger.info(
                "Starting incremental copy from TID 0x%016x",
                u64(start_tid),
            )
        else:
            effective_start = None
    except BaseException:
        self._instance_pool.putconn(wm_conn)
        raise
```

Then replace `other.iterator()` call and add watermark tracking to the main loop. In the `executor` try block, change the iterator:

```python
        # ── Watermark tracking ───────────────────────────────────
        dispatched = []  # [(tid_int, future), ...]
        watermark_idx = 0
        _last_wm_flush = begin_time
        _wm_flush_interval = 1.0  # seconds

        executor = ThreadPoolExecutor(max_workers=num_workers)
        try:
            for txn_info in other.iterator(start=effective_start):
```

In the worker function, pass `idempotent`:

```python
            def _write_worker(txn_data):
                nonlocal _written_txns, _written_objs, _written_blobs, _written_errors
                try:
                    conn = _get_worker_conn()
                    _write_prepared_transaction(
                        conn,
                        txn_data,
                        hp,
                        extra_columns,
                        processors,
                        s3_client=self._s3_client,
                        blob_threshold=self._blob_threshold,
                        idempotent=idempotent,
                    )
```

After dispatching a future (after `in_flight[oid] = future`), track it and advance watermark:

```python
                dispatched.append((txn_data["tid_int"], future))

                # Advance watermark: highest contiguous committed TID.
                while watermark_idx < len(dispatched):
                    _wm_tid, _wm_fut = dispatched[watermark_idx]
                    if not _wm_fut.done():
                        break
                    _wm_fut.result()  # re-raise worker errors
                    watermark_idx += 1

                # Flush watermark to PG periodically.
                now_wm = time.time()
                if watermark_idx > 0 and now_wm - _last_wm_flush >= _wm_flush_interval:
                    _wm_tid_val = dispatched[watermark_idx - 1][0]
                    wm_conn.execute(
                        "INSERT INTO migration_watermark (id, tid) "
                        "VALUES (TRUE, %s) "
                        "ON CONFLICT (id) DO UPDATE SET tid = EXCLUDED.tid",
                        (_wm_tid_val,),
                    )
                    _last_wm_flush = now_wm

                # Prune dispatched list to avoid unbounded memory.
                if watermark_idx > 1000:
                    dispatched = dispatched[watermark_idx:]
                    watermark_idx = 0
```

After the drain loop (after `executor.shutdown` wait completes), do a final watermark flush and then drop the table:

```python
            # Final watermark flush before dropping.
            while watermark_idx < len(dispatched):
                _wm_tid, _wm_fut = dispatched[watermark_idx]
                if _wm_fut.done():
                    _wm_fut.result()
                    watermark_idx += 1
                else:
                    break

            if watermark_idx > 0:
                _wm_tid_val = dispatched[watermark_idx - 1][0]
                wm_conn.execute(
                    "INSERT INTO migration_watermark (id, tid) "
                    "VALUES (TRUE, %s) "
                    "ON CONFLICT (id) DO UPDATE SET tid = EXCLUDED.tid",
                    (_wm_tid_val,),
                )

            # Clean completion — drop watermark table.
            wm_conn.execute("DROP TABLE IF EXISTS migration_watermark")
```

In the `finally` block (after returning worker connections), return the watermark connection:

```python
        finally:
            for conn in worker_conns:
                with contextlib.suppress(Exception):
                    self._instance_pool.putconn(conn)
            with contextlib.suppress(Exception):
                self._instance_pool.putconn(wm_conn)
```

Also add the missing import at the top of the method if not already present — `u64` and `p64` are already imported at module level.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd sources/zodb-pgjsonb && python -m pytest tests/test_incremental_parallel.py::TestWatermarkLifecycle -v`

Expected: Both tests PASS.

- [ ] **Step 5: Run full test suite to check for regressions**

Run: `cd sources/zodb-pgjsonb && python -m pytest tests/test_blob_migration.py -v`

Expected: All existing parallel copy tests still pass.

- [ ] **Step 6: Commit**

```bash
cd sources/zodb-pgjsonb
git add src/zodb_pgjsonb/storage.py tests/test_incremental_parallel.py
git commit -m "feat: watermark table lifecycle in parallel copy path"
```

---

## Task 5: Incremental parallel resume integration test

End-to-end: copy partially, simulate interruption, resume with `start_tid`, verify all data.

**Files:**
- Test: `sources/zodb-pgjsonb/tests/test_incremental_parallel.py`

- [ ] **Step 1: Write the integration test**

Append to `tests/test_incremental_parallel.py`:

```python
class TestIncrementalParallelResume:
    """End-to-end: interrupt parallel copy, resume incrementally."""

    @pytest.fixture
    def temp_dir(self):
        d = tempfile.mkdtemp()
        yield d
        shutil.rmtree(d)

    @pytest.fixture
    def source_with_10_txns(self, temp_dir):
        """FileStorage with 10 explicit transactions."""
        fs_path = os.path.join(temp_dir, "source.fs")
        blob_dir = os.path.join(temp_dir, "blobs")
        os.makedirs(blob_dir)
        source = FileStorage(fs_path, blob_dir=blob_dir)
        db = ZODB.DB(source)
        conn = db.open()
        root = conn.root()
        for i in range(10):
            root[f"key{i}"] = PersistentMapping({"val": i})
            txn_mod.commit()
        conn.close()
        db.close()
        return FileStorage(fs_path, blob_dir=blob_dir, read_only=True)

    def test_resume_after_interruption(self, source_with_10_txns):
        """Interrupted parallel copy + incremental resume = all data present."""
        clean_db()
        dest = PGJsonbStorage(DSN, pool_max_size=4)

        # Phase 1: Interrupt after ~4 worker commits
        original_write = _write_prepared_transaction
        call_count = 0

        def _interrupt_after_4(*args, **kwargs):
            nonlocal call_count
            original_write(*args, **kwargs)
            call_count += 1
            if call_count >= 4:
                raise KeyboardInterrupt("simulated interruption")

        import zodb_pgjsonb.storage as storage_mod

        storage_mod._write_prepared_transaction = _interrupt_after_4
        try:
            with pytest.raises(KeyboardInterrupt):
                dest.copyTransactionsFrom(source_with_10_txns, workers=2)
        finally:
            storage_mod._write_prepared_transaction = original_write
        dest.close()

        # Read watermark
        conn = psycopg.connect(DSN)
        with conn.cursor() as cur:
            cur.execute("SELECT tid FROM migration_watermark WHERE id = TRUE")
            watermark_row = cur.fetchone()
        conn.close()
        assert watermark_row is not None
        watermark_tid = watermark_row[0]

        # Phase 2: Resume with start_tid from watermark
        dest2 = PGJsonbStorage(DSN, pool_max_size=4)
        resume_tid = p64(watermark_tid + 1)
        dest2.copyTransactionsFrom(
            source_with_10_txns, workers=2, start_tid=resume_tid
        )

        # Verify ALL data is present (11 txns: 1 root + 10 explicit)
        dest_db = ZODB.DB(dest2)
        conn2 = dest_db.open()
        root = conn2.root()
        for i in range(10):
            assert root[f"key{i}"]["val"] == i, f"key{i} missing or wrong"
        conn2.close()
        dest_db.close()
        source_with_10_txns.close()

    def test_fresh_parallel_no_watermark_overhead(self, source_with_10_txns):
        """Fresh parallel copy (no start_tid) drops watermark on success."""
        clean_db()
        dest = PGJsonbStorage(DSN, pool_max_size=4)
        dest.copyTransactionsFrom(source_with_10_txns, workers=2)

        # All data intact
        dest_db = ZODB.DB(dest)
        conn = dest_db.open()
        root = conn.root()
        for i in range(10):
            assert root[f"key{i}"]["val"] == i
        conn.close()
        dest_db.close()

        # Watermark table gone
        pg_conn = psycopg.connect(DSN)
        with pg_conn.cursor() as cur:
            cur.execute(
                "SELECT to_regclass('migration_watermark') IS NOT NULL"
            )
            assert cur.fetchone()[0] is False
        pg_conn.close()
        source_with_10_txns.close()
```

- [ ] **Step 2: Run tests**

Run: `cd sources/zodb-pgjsonb && python -m pytest tests/test_incremental_parallel.py::TestIncrementalParallelResume -v`

Expected: Both PASS.

- [ ] **Step 3: Commit**

```bash
cd sources/zodb-pgjsonb
git add tests/test_incremental_parallel.py
git commit -m "test: end-to-end incremental parallel resume"
```

---

## Task 6: zodb-convert — remove guard and pass `start_tid` through delegation

**Files:**
- Modify: `sources/zodb-convert/src/zodb_convert/copier.py:84-131`
- Modify: `sources/zodb-convert/tests/test_copier.py:316-381`

- [ ] **Step 1: Update tests in zodb-convert**

In `sources/zodb-convert/tests/test_copier.py`, replace `TestParallelDelegation`:

```python
class TestParallelDelegation:
    """Test _try_parallel_delegation and workers path in copy_transactions."""

    def test_delegation_success(self):
        """Destination supports copyTransactionsFrom(workers=N)."""
        source = MagicMock()
        dest = MagicMock()
        dest.copyTransactionsFrom = MagicMock()

        result = _try_parallel_delegation(source, dest, workers=4)
        assert result == (None, None, None)
        dest.copyTransactionsFrom.assert_called_once_with(source, workers=4)

    def test_delegation_with_start_tid(self):
        """Delegation passes start_tid when set."""
        from ZODB.utils import p64

        source = MagicMock()
        dest = MagicMock()
        dest.copyTransactionsFrom = MagicMock()

        start = p64(100)
        result = _try_parallel_delegation(source, dest, workers=4, start_tid=start)
        assert result == (None, None, None)
        dest.copyTransactionsFrom.assert_called_once_with(
            source, workers=4, start_tid=start
        )

    def test_delegation_no_method(self):
        """Destination has no copyTransactionsFrom at all."""
        source = MagicMock()
        dest = MagicMock(spec=[])  # no attributes

        result = _try_parallel_delegation(source, dest, workers=4)
        assert result is None

    def test_delegation_no_workers_support(self):
        """Destination's copyTransactionsFrom doesn't accept workers kwarg."""
        source = MagicMock()
        dest = MagicMock()
        dest.copyTransactionsFrom = MagicMock(side_effect=TypeError("unexpected kwarg"))

        result = _try_parallel_delegation(source, dest, workers=2)
        assert result is None

    def test_delegation_start_tid_not_supported(self):
        """Destination doesn't support start_tid — falls back."""
        from ZODB.utils import p64

        source = MagicMock()
        dest = MagicMock()
        dest.copyTransactionsFrom = MagicMock(
            side_effect=TypeError("unexpected kwarg")
        )

        result = _try_parallel_delegation(
            source, dest, workers=2, start_tid=p64(100)
        )
        assert result is None

    def test_copy_transactions_delegates_when_workers_gt_1(
        self, populated_source, dest_filestorage
    ):
        """copy_transactions with workers>1 tries delegation, falls back on TypeError."""
        # FileStorage.copyTransactionsFrom doesn't accept workers → TypeError fallback
        txn_count, obj_count, _blob_count = copy_transactions(
            populated_source, dest_filestorage, workers=2
        )
        # Should have fallen back to sequential copy and succeeded
        assert txn_count == 4  # initial root + 3 explicit
        assert obj_count > 0

    def test_copy_transactions_delegates_with_start_tid(
        self, populated_source, dest_filestorage
    ):
        """copy_transactions with workers>1 and start_tid delegates both."""
        from ZODB.utils import p64

        # FileStorage doesn't support workers → falls back to sequential
        txn_count, obj_count, _blob_count = copy_transactions(
            populated_source, dest_filestorage, start_tid=p64(0), workers=4
        )
        assert txn_count == 4
        assert obj_count > 0

    def test_copy_transactions_skips_delegation_on_dry_run(
        self, populated_source, dest_filestorage
    ):
        """workers>1 is ignored when dry_run=True."""
        txn_count, obj_count, _blob_count = copy_transactions(
            populated_source, dest_filestorage, dry_run=True, workers=4
        )
        assert txn_count == 4
        assert obj_count > 0
        # Destination should still be empty (dry run)
        assert storage_has_data(dest_filestorage) is False
```

- [ ] **Step 2: Run tests to see current state**

Run: `cd sources/zodb-convert && python -m pytest tests/test_copier.py::TestParallelDelegation -v`

Expected: New tests fail (`test_delegation_with_start_tid`, `test_delegation_start_tid_not_supported`, `test_copy_transactions_delegates_with_start_tid`). Old `test_copy_transactions_skips_delegation_on_incremental` is removed.

- [ ] **Step 3: Modify `_try_parallel_delegation` and `copy_transactions`**

In `sources/zodb-convert/src/zodb_convert/copier.py`:

Replace `_try_parallel_delegation` (line ~84):

```python
def _try_parallel_delegation(source, destination, workers, start_tid=None):
    """Try delegating to the destination's parallel copyTransactionsFrom.

    Returns (txn_count, obj_count, blob_count) on success, or None if the
    destination doesn't support the *workers* parameter.  No hard dependency
    on any specific storage implementation — pure duck typing.
    """
    copy_method = getattr(destination, "copyTransactionsFrom", None)
    if copy_method is None:
        log.info("Destination has no copyTransactionsFrom, using generic copier.")
        return None

    kwargs = {"workers": workers}
    if start_tid is not None:
        kwargs["start_tid"] = start_tid

    try:
        log.info(
            "Delegating to destination.copyTransactionsFrom(%s).",
            ", ".join(f"{k}={v!r}" for k, v in kwargs.items()),
        )
        copy_method(source, **kwargs)
    except TypeError:
        # Destination's copyTransactionsFrom doesn't accept these kwargs.
        log.info(
            "Destination doesn't support parallel copy, "
            "falling back to generic sequential copier."
        )
        return None

    # Destination handled everything including its own progress logging.
    # Exact per-object counts are unavailable; return None as sentinel.
    return None, None, None
```

Replace the guard in `copy_transactions` (line ~128):

```python
    if workers > 1 and not dry_run:
        result = _try_parallel_delegation(source, destination, workers, start_tid)
        if result is not None:
            return result
        # Fall through to generic sequential copier.
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd sources/zodb-convert && python -m pytest tests/test_copier.py -v`

Expected: All tests PASS.

- [ ] **Step 5: Commit**

```bash
cd sources/zodb-convert
git add src/zodb_convert/copier.py tests/test_copier.py
git commit -m "feat: pass start_tid through parallel delegation for incremental resume"
```

---

## Task 7: Run full test suites and verify

**Files:** (no changes — verification only)

- [ ] **Step 1: Run zodb-pgjsonb full suite**

Run: `cd sources/zodb-pgjsonb && python -m pytest -v`

Expected: All tests pass (existing + new incremental parallel tests).

- [ ] **Step 2: Run zodb-convert full suite**

Run: `cd sources/zodb-convert && python -m pytest -v`

Expected: All tests pass.

- [ ] **Step 3: Run ruff on both projects**

Run: `cd sources/zodb-pgjsonb && ruff check . && ruff format --check .`
Run: `cd sources/zodb-convert && ruff check . && ruff format --check .`

Expected: No issues.

- [ ] **Step 4: Fix any issues found, then commit**

If ruff or tests surface problems, fix and commit:

```bash
git add -u && git commit -m "fix: address lint/test issues"
```
