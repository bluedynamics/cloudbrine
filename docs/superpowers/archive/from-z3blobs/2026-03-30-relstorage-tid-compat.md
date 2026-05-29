# RelStorage TID Compatibility Fix

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix `AttributeError: 'RelStorage' object has no attribute '_tid'` so S3BlobStorage works with RelStorage as a base storage.

**Architecture:** Extract TID resolution into a helper that supports both BaseStorage (`_tid` attribute) and RelStorage (`_tpc_phase.committing_tid_lock.tid`). For RelStorage, force `LOCK_EARLY` so the TID is allocated during `tpc_vote` rather than deferred to `tpc_finish` — this is required because S3 uploads must happen before commit for consistency. Detection is lazy (import-time check for `relstorage` package), monkey-patch is applied once at first use.

**Tech Stack:** Python, ZODB, RelStorage (optional runtime dep), moto (tests)

**Issue:** [bluedynamics/zodb-s3blobs#8](https://github.com/bluedynamics/zodb-s3blobs/issues/8)

---

## File Structure

| File | Action | Responsibility |
|------|--------|----------------|
| `src/zodb_s3blobs/storage.py` | Modify | Add `_extract_base_tid()` helper, update `tpc_vote`, add LOCK_EARLY forcing |
| `tests/test_storage.py` | Modify | Add tests for TID extraction with RelStorage-like mock, update fragile `_tid` access |

## Background: Why LOCK_EARLY

RelStorage 3.x defers TID allocation to `tpc_finish` for shorter lock hold times.
S3BlobStorage needs the TID in `tpc_vote` to construct the S3 key before uploading.
`LOCK_EARLY` (env var `RELSTORAGE_LOCK_EARLY`) restores RelStorage 2.x behavior:
allocate TID during `tpc_vote`. This holds the commit lock slightly longer (through the
S3 upload), but guarantees consistency — if the upload fails, we can still abort cleanly.

The monkey-patch targets `relstorage.storage.tpc.vote.LOCK_EARLY` (the module-level
name used in the `_vote()` method's `if` check). The `from . import LOCK_EARLY` in
`vote.py` creates a local binding, so we must patch in `vote`'s namespace, not
`__init__`'s.

---

### Task 1: Add TID extraction helper and LOCK_EARLY forcing

**Files:**
- Modify: `src/zodb_s3blobs/storage.py:19-35` (class definition, `__init__`)
- Modify: `src/zodb_s3blobs/storage.py:94-101` (`tpc_vote`)

- [ ] **Step 1: Write failing tests for RelStorage-like TID extraction**

Add a new test class to `tests/test_storage.py` that uses a mock storage mimicking
RelStorage's TID storage pattern (no `_tid`, TID in `_tpc_phase.committing_tid_lock.tid`):

```python
class TestRelStorageTidExtraction:
    """Test TID extraction from RelStorage-like base storages."""

    def _make_relstorage_mock(self, tmp_path):
        """Create a mock storage that behaves like RelStorage after tpc_vote.

        RelStorage stores TID in _tpc_phase.committing_tid_lock.tid
        instead of _tid.
        """
        base = MappingStorage()
        # Remove _tid to simulate RelStorage (which never sets it)
        original_tpc_vote = base.tpc_vote

        class FakeCommittingTidLock:
            def __init__(self, tid):
                self.tid = tid
                self.tid_int = int.from_bytes(tid)

        class FakeTPCPhase:
            committing_tid_lock = None

        base._tpc_phase = FakeTPCPhase()

        def patched_tpc_vote(transaction):
            original_tpc_vote(transaction)
            # After real vote, move _tid into the RelStorage-style location
            tid = base._tid
            base._tpc_phase.committing_tid_lock = FakeCommittingTidLock(tid)
            del base._tid

        base.tpc_vote = patched_tpc_vote
        return base

    def test_tpc_vote_works_with_relstorage_like_base(
        self, s3_env, s3_client, blob_cache, tmp_path
    ):
        base = self._make_relstorage_mock(tmp_path)
        storage = S3BlobStorage(
            base, s3_client, blob_cache, temp_dir=str(tmp_path / "staging")
        )

        oid = p64(1)
        blob_path = _make_blob_file(tmp_path, b"relstorage test")
        txn = transaction.get()
        storage.tpc_begin(txn)
        storage.storeBlob(oid, p64(0), b"pickle", blob_path, "", txn)
        storage.tpc_vote(txn)

        # Blob should be in S3
        keys = list(s3_client.list_objects("blobs/"))
        assert len(keys) == 1

        tid = storage.tpc_finish(txn)
        assert tid is not None

    def test_tpc_vote_still_works_with_basestorage(
        self, storage, s3_client, tmp_path
    ):
        """Verify MappingStorage (BaseStorage) still works after the change."""
        oid = p64(1)
        blob_path = _make_blob_file(tmp_path, b"basestorage test")
        txn = transaction.get()
        storage.tpc_begin(txn)
        storage.storeBlob(oid, p64(0), b"pickle", blob_path, "", txn)
        storage.tpc_vote(txn)

        keys = list(s3_client.list_objects("blobs/"))
        assert len(keys) == 1

        tid = storage.tpc_finish(txn)
        assert tid is not None

    def test_extract_base_tid_raises_on_unknown_storage(
        self, s3_env, s3_client, blob_cache, tmp_path
    ):
        """If neither _tid nor RelStorage path exists, raise RuntimeError."""
        base = MappingStorage()

        storage = S3BlobStorage(
            base, s3_client, blob_cache, temp_dir=str(tmp_path / "staging")
        )

        oid = p64(1)
        blob_path = _make_blob_file(tmp_path, b"unknown storage")
        txn = transaction.get()
        storage.tpc_begin(txn)
        storage.storeBlob(oid, p64(0), b"pickle", blob_path, "", txn)

        # Simulate a storage that has neither _tid nor _tpc_phase after vote
        original_vote = base.tpc_vote

        def vote_no_tid(transaction):
            original_vote(transaction)
            del base._tid

        base.tpc_vote = vote_no_tid

        with pytest.raises(RuntimeError, match="Cannot determine TID"):
            storage.tpc_vote(txn)

        storage.tpc_abort(txn)
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `cd /home/jensens/ws/cdev/z3blobs && python -m pytest tests/test_storage.py::TestRelStorageTidExtraction -v`

Expected: FAIL — `test_tpc_vote_works_with_relstorage_like_base` fails with
`AttributeError: 'MappingStorage' object has no attribute '_tid'` (because we
deleted it). `test_extract_base_tid_raises_on_unknown_storage` fails because
`tpc_vote` doesn't raise RuntimeError. `test_tpc_vote_still_works_with_basestorage`
passes (existing behavior).

- [ ] **Step 3: Implement `_extract_base_tid()` and update `tpc_vote`**

In `src/zodb_s3blobs/storage.py`, add a helper method and update `tpc_vote`:

```python
def _extract_base_tid(self):
    """Extract the current transaction TID from the base storage.

    Supports two storage backends:
    - BaseStorage subclasses (MappingStorage, FileStorage): ``_tid`` attribute
    - RelStorage: ``_tpc_phase.committing_tid_lock.tid``
      (requires LOCK_EARLY so TID is allocated during tpc_vote)
    """
    # BaseStorage path (MappingStorage, FileStorage)
    tid = getattr(self.__storage, '_tid', None)
    if tid is not None:
        return tid
    # RelStorage path: TID lives in the TPC phase's lock object
    phase = getattr(self.__storage, '_tpc_phase', None)
    if phase is not None:
        lock = getattr(phase, 'committing_tid_lock', None)
        if lock is not None:
            tid = getattr(lock, 'tid', None)
            if tid is not None:
                return tid
    raise RuntimeError(
        "Cannot determine TID after tpc_vote. "
        "The base storage must expose _tid (BaseStorage) "
        "or _tpc_phase.committing_tid_lock.tid (RelStorage with LOCK_EARLY)."
    )
```

Update `tpc_vote` to use the helper (replace lines 94-101):

```python
def tpc_vote(self, transaction):
    self.__storage.tpc_vote(transaction)
    if self._pending_blobs:
        tid = self._extract_base_tid()
        for oid, staged_path in self._pending_blobs.items():
            key = self._s3_key(oid, tid)
            self._s3_client.upload_file(staged_path, key)
            self._uploaded_keys.append((oid, tid, key))
```

Note: the `if self._pending_blobs:` guard avoids calling `_extract_base_tid()` when
there are no blobs to upload — no need to probe internals for non-blob transactions.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `cd /home/jensens/ws/cdev/z3blobs && python -m pytest tests/test_storage.py::TestRelStorageTidExtraction -v`

Expected: all 3 tests PASS.

- [ ] **Step 5: Run the full test suite to verify no regressions**

Run: `cd /home/jensens/ws/cdev/z3blobs && python -m pytest tests/ -v`

Expected: all tests PASS. The existing tests use MappingStorage which has `_tid`,
so they continue to work via the BaseStorage path in `_extract_base_tid()`.

- [ ] **Step 6: Commit**

```bash
git add src/zodb_s3blobs/storage.py tests/test_storage.py
git commit -m "fix: extract TID from base storage via helper, supporting RelStorage

Fixes bluedynamics/zodb-s3blobs#8. The _tid attribute is a private
implementation detail of BaseStorage, not available on RelStorage.
Add _extract_base_tid() that checks both BaseStorage._tid and
RelStorage._tpc_phase.committing_tid_lock.tid."
```

---

### Task 2: Add LOCK_EARLY forcing for RelStorage

When RelStorage is the base storage, `committing_tid_lock` is only populated during
`tpc_vote` if `LOCK_EARLY` is True (otherwise TID allocation is deferred to
`tpc_finish`). We must force this so the TID is available for S3 uploads.

**Files:**
- Modify: `src/zodb_s3blobs/storage.py:28-35` (`__init__`)
- Modify: `tests/test_storage.py`

- [ ] **Step 1: Write failing test for LOCK_EARLY forcing**

Add a test to `TestRelStorageTidExtraction`:

```python
def test_lock_early_forced_for_relstorage(self, s3_env, tmp_path):
    """When base storage is RelStorage, LOCK_EARLY must be forced."""
    try:
        import relstorage.storage.tpc.vote as vote_mod
    except ImportError:
        pytest.skip("RelStorage not installed")

    # Create an actual RelStorage instance or check the flag
    # Since we may not have a PG database, just verify the flag is set
    from zodb_s3blobs.storage import _ensure_relstorage_lock_early

    # Before: might be False
    original = vote_mod.LOCK_EARLY
    try:
        vote_mod.LOCK_EARLY = False
        _ensure_relstorage_lock_early()
        assert vote_mod.LOCK_EARLY is True
    finally:
        vote_mod.LOCK_EARLY = original
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `cd /home/jensens/ws/cdev/z3blobs && python -m pytest tests/test_storage.py::TestRelStorageTidExtraction::test_lock_early_forced_for_relstorage -v`

Expected: FAIL — `_ensure_relstorage_lock_early` does not exist yet (ImportError).
Or SKIP if RelStorage is not installed.

- [ ] **Step 3: Implement `_ensure_relstorage_lock_early()`**

Add a module-level function and a flag near the top of `src/zodb_s3blobs/storage.py`
(after the existing imports and before the class):

```python
_relstorage_lock_early_applied = False


def _ensure_relstorage_lock_early():
    """Force RelStorage to allocate TID during tpc_vote (LOCK_EARLY).

    RelStorage 3.x defers TID allocation to tpc_finish for shorter lock
    hold times. S3BlobStorage needs the TID in tpc_vote to construct the
    S3 key before uploading. Without LOCK_EARLY, the TID is not available.

    This monkey-patches the module-level LOCK_EARLY flag in
    relstorage.storage.tpc.vote. The flag is read by AbstractVote._vote()
    to decide whether to call _lock_and_move(vote_only=True).

    Safe to call multiple times (idempotent).
    """
    global _relstorage_lock_early_applied
    if _relstorage_lock_early_applied:
        return
    try:
        import relstorage.storage.tpc.vote as vote_mod
    except ImportError:
        return
    if not vote_mod.LOCK_EARLY:
        vote_mod.LOCK_EARLY = True
        logger.info(
            "Forced RELSTORAGE_LOCK_EARLY=True for S3BlobStorage "
            "TID availability during tpc_vote"
        )
    _relstorage_lock_early_applied = True
```

Call it from `__init__` when the base storage looks like RelStorage:

```python
def __init__(self, base_storage, s3_client, cache, temp_dir=None):
    self.__storage = base_storage
    self._s3_client = s3_client
    self._cache = cache
    self._pending_blobs = {}  # {oid: staged_path}
    self._uploaded_keys = []  # [(oid, tid, s3_key)]
    self._temp_dir = temp_dir or tempfile.mkdtemp()
    os.makedirs(self._temp_dir, exist_ok=True, mode=0o700)
    # Force LOCK_EARLY if RelStorage is involved so TID is
    # available during tpc_vote for S3 key construction.
    if hasattr(base_storage, '_tpc_phase'):
        _ensure_relstorage_lock_early()
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `cd /home/jensens/ws/cdev/z3blobs && python -m pytest tests/test_storage.py::TestRelStorageTidExtraction::test_lock_early_forced_for_relstorage -v`

Expected: PASS (or SKIP if RelStorage not installed).

- [ ] **Step 5: Run the full test suite**

Run: `cd /home/jensens/ws/cdev/z3blobs && python -m pytest tests/ -v`

Expected: all tests PASS.

- [ ] **Step 6: Commit**

```bash
git add src/zodb_s3blobs/storage.py tests/test_storage.py
git commit -m "fix: force LOCK_EARLY for RelStorage base storage

When RelStorage is detected as the base storage (via _tpc_phase attr),
monkey-patch relstorage.storage.tpc.vote.LOCK_EARLY = True so the TID
is allocated during tpc_vote. Without this, RelStorage defers TID
allocation to tpc_finish and S3 uploads cannot determine the blob key."
```

---

### Task 3: Fix fragile `_tid` access in pending blob test

**Files:**
- Modify: `tests/test_storage.py:307-323` (`test_load_blob_returns_pending_after_vote`)

- [ ] **Step 1: Update the test to use `_extract_base_tid()` instead of `storage._tid`**

The test at line 318 accesses `storage._tid` which goes through `__getattr__` to
the base storage. This works for MappingStorage but would fail for RelStorage.
Use the same extraction path as production code:

```python
def test_load_blob_returns_pending_after_vote(self, storage, tmp_path):
    """After tpc_vote (blob in S3 AND pending), loadBlob still works."""
    oid = p64(1)
    blob_content = b"voted blob data"
    blob_path = _make_blob_file(tmp_path, blob_content)

    txn = transaction.get()
    storage.tpc_begin(txn)
    storage.storeBlob(oid, p64(0), b"pickle", blob_path, "", txn)
    storage.tpc_vote(txn)

    tid = storage._extract_base_tid()
    result = storage.loadBlob(oid, tid)
    assert os.path.exists(result)
    with open(result, "rb") as f:
        assert f.read() == blob_content

    storage.tpc_finish(txn)
```

- [ ] **Step 2: Run the test**

Run: `cd /home/jensens/ws/cdev/z3blobs && python -m pytest tests/test_storage.py::TestLoadPendingBlob::test_load_blob_returns_pending_after_vote -v`

Expected: PASS.

- [ ] **Step 3: Run full suite**

Run: `cd /home/jensens/ws/cdev/z3blobs && python -m pytest tests/ -v`

Expected: all tests PASS.

- [ ] **Step 4: Commit**

```bash
git add tests/test_storage.py
git commit -m "test: replace fragile _tid access with _extract_base_tid()"
```

---

### Task 4: Update docs

**Files:**
- Modify: `CHANGES.md:1-3`
- Modify: `README.md:51-71`

- [ ] **Step 1: Add changelog entry**

Add a new version section at the top of `CHANGES.md` (after the `# Changelog` heading):

```markdown
## 1.0.6

- Fix `AttributeError: 'RelStorage' object has no attribute '_tid'` when using
  RelStorage as base storage (#8). S3BlobStorage now extracts the TID from
  RelStorage's internal TPC phase object and forces `LOCK_EARLY` so the TID is
  available during `tpc_vote` for S3 key construction.
```

- [ ] **Step 2: Add RelStorage note to README**

In `README.md`, expand the RelStorage section (after the config example, before
`## Configuration Reference`) with a note about the LOCK_EARLY trade-off:

```markdown
**Note:** When wrapping RelStorage, `zodb-s3blobs` automatically enables
RelStorage's `LOCK_EARLY` mode (equivalent to `RELSTORAGE_LOCK_EARLY=1`). This
causes the database commit lock to be held slightly longer — through the S3 blob
upload — to ensure transactional consistency. This is the same behavior as
RelStorage 2.x and is required so that blob uploads complete before the
transaction commits.
```

- [ ] **Step 3: Commit**

```bash
git add CHANGES.md README.md
git commit -m "docs: add changelog and RelStorage LOCK_EARLY note"
```

---

## Summary of changes

| File | Change |
|------|--------|
| `src/zodb_s3blobs/storage.py` | Add `_extract_base_tid()` method, add `_ensure_relstorage_lock_early()` module function, update `tpc_vote` to use helper, call LOCK_EARLY forcing from `__init__` |
| `tests/test_storage.py` | Add `TestRelStorageTidExtraction` class with 4 tests, fix fragile `_tid` access |
| `CHANGES.md` | Changelog entry for 1.0.6 |
| `README.md` | RelStorage LOCK_EARLY note |
