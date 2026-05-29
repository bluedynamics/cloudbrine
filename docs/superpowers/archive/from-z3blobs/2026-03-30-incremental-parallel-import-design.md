# Incremental Parallel Import with Watermark

**Issue:** [bluedynamics/zodb-pgjsonb#24](https://github.com/bluedynamics/zodb-pgjsonb/issues/24)
**Date:** 2026-03-30

## Problem

`zodb-convert --incremental -w 8` silently falls back to sequential copy because
`copy_transactions()` guards parallel delegation with `start_tid is None`.

Even if that guard were removed, resuming after an interrupted parallel import is
unsafe: transactions are dispatched in order but committed out of order by worker
threads. An interruption leaves TID gaps in the destination. `lastTransaction()`
returns the highest committed TID, so naive incremental resume skips the gaps —
permanently losing transactions.

## Solution

A **low watermark** tracks the highest TID where all prior TIDs are also
committed. On resume, re-copy from the watermark (not `lastTransaction()`).
Already-committed TIDs above the watermark are skipped via `ON CONFLICT DO
NOTHING`.

## Changes

### zodb-pgjsonb (parallel writer)

#### 1. `copyTransactionsFrom` API

```python
def copyTransactionsFrom(self, other, workers=1, start_tid=None):
```

New optional `start_tid` parameter. Passed through to
`_copyTransactionsFrom_parallel` and `_copyTransactionsFrom_sequential`.

Both paths call `other.iterator(start=start_tid)`.

#### 2. On-demand `migration_watermark` table

Single-row table, created at parallel copy start, dropped on successful
completion:

```sql
CREATE TABLE IF NOT EXISTS migration_watermark (
    id      BOOLEAN PRIMARY KEY DEFAULT TRUE CHECK (id),  -- single-row constraint
    tid     BIGINT NOT NULL
);
```

Lifecycle:
- **Start:** `CREATE TABLE IF NOT EXISTS`. If row exists (resume), read the
  watermark TID.
- **During copy:** main thread updates `tid` as contiguous progress advances.
- **Completion:** `DROP TABLE migration_watermark` — clean state means the
  migration finished.

#### 3. Resume logic

When `start_tid` is provided and `migration_watermark` exists:

```python
effective_start = min(start_tid, p64(watermark_tid + 1))
```

The watermark may be behind `start_tid` (gap case), so use the lower value to
ensure no TIDs are skipped.

Iterate `other.iterator(start=effective_start)`.

#### 4. Watermark advancement (main thread)

The main thread dispatches transactions in source order and tracks
`(tid, future)` pairs. After any future completes, it advances the watermark:

```python
dispatched = []  # [(tid_int, future), ...]
watermark_idx = 0

# After dispatching / after blocking waits:
while watermark_idx < len(dispatched):
    tid_int, fut = dispatched[watermark_idx]
    if not fut.done():
        break
    fut.result()  # re-raise worker errors
    watermark_idx += 1

if advanced:
    conn.execute(
        "UPDATE migration_watermark SET tid = %s WHERE id = TRUE",
        (dispatched[watermark_idx - 1][0],),
    )
```

The watermark UPDATE uses a dedicated connection (not a worker connection) to
avoid interfering with worker transactions. To avoid excessive PG round-trips,
the watermark is flushed at most once per second (or every 100 advancements,
whichever comes first).

#### 5. `ON CONFLICT DO NOTHING` in `_write_prepared_transaction`

When resuming, some TIDs above the watermark may already be committed. All
INSERT statements need conflict handling:

| Table | PK | Conflict clause |
|---|---|---|
| `transaction_log` | `tid` | `ON CONFLICT (tid) DO NOTHING` |
| `object_state` (HF) | `zoid` | `ON CONFLICT (zoid) DO NOTHING` |
| `object_history` (HP) | `(zoid, tid)` | `ON CONFLICT (zoid, tid) DO NOTHING` |
| `blob_state` | `(zoid, tid)` | `ON CONFLICT (zoid, tid) DO NOTHING` |

The `DO NOTHING` is safe because the conflicting rows contain identical source
data — they were committed from the same source transaction before the
interruption.

`ON CONFLICT` handling is only needed during resume. A new boolean parameter
`idempotent=False` on `_write_prepared_transaction` controls whether the
conflict clauses are added, avoiding any overhead on fresh imports.

`idempotent=True` is set whenever `start_tid is not None` — this covers both
interrupted parallel imports (watermark exists) and clean incremental resumes
(watermark dropped, but `start_tid` set by `get_incremental_start_tid`). In
the latter case the conflict clauses are harmless (no duplicates exist).

#### 6. Memory management for `dispatched` list

The `dispatched` list grows with every transaction. To avoid unbounded memory,
entries below `watermark_idx` can be pruned periodically (e.g. every 1000
transactions):

```python
if watermark_idx > 1000:
    dispatched = dispatched[watermark_idx:]
    watermark_idx = 0
```

### zodb-convert (CLI)

#### 1. Remove `start_tid is None` guard

In `copy_transactions()`, change:

```python
# Before:
if workers > 1 and not dry_run and start_tid is None:
    result = _try_parallel_delegation(source, destination, workers)

# After:
if workers > 1 and not dry_run:
    result = _try_parallel_delegation(source, destination, workers, start_tid)
```

#### 2. Pass `start_tid` through delegation

```python
def _try_parallel_delegation(source, destination, workers, start_tid=None):
    ...
    kwargs = {"workers": workers}
    if start_tid is not None:
        kwargs["start_tid"] = start_tid
    copy_method(source, **kwargs)
```

Using `**kwargs` so that destinations not supporting `start_tid` still get the
`TypeError` fallback to sequential copy (same pattern as `workers`).

#### 3. Update tests

- Remove `test_copy_transactions_skips_delegation_on_incremental` (behavior no
  longer exists).
- Add test: delegation passes `start_tid` when set.
- Add test: delegation with `start_tid` falls back to sequential when
  destination doesn't support it (TypeError).

## Data flow

```
zodb-convert --incremental -w 8
    │
    ├─ get_incremental_start_tid() → start_tid
    │
    └─ copy_transactions(src, dst, start_tid=X, workers=8)
        │
        └─ _try_parallel_delegation(src, dst, 8, start_tid=X)
            │
            └─ dst.copyTransactionsFrom(src, workers=8, start_tid=X)
                │
                ├─ CREATE TABLE IF NOT EXISTS migration_watermark
                ├─ Read existing watermark (if resume)
                ├─ effective_start = min(start_tid, watermark+1)
                │
                ├─ for txn in src.iterator(start=effective_start):
                │   ├─ main thread: _prepare_transaction()
                │   ├─ dispatch to worker pool
                │   │   └─ _write_prepared_transaction(idempotent=True)
                │   │       └─ INSERT ... ON CONFLICT DO NOTHING
                │   └─ main thread: advance watermark
                │
                └─ DROP TABLE migration_watermark (success)
```

## Edge cases

1. **Fresh import with workers>1:** No `migration_watermark` table exists, no
   `start_tid` → `idempotent=False`, no conflict clauses. Zero overhead.

2. **Interrupted fresh import, resume with `--incremental -w 8`:**
   `start_tid` comes from `get_incremental_start_tid()` (based on
   `lastTransaction()`). Watermark table exists with a potentially lower TID.
   Resume from `min(start_tid, watermark+1)`. Already-committed TIDs are
   skipped.

3. **Clean completion followed by `--incremental`:** Watermark table was
   dropped. `start_tid` from `get_incremental_start_tid()` is used directly. No
   gaps possible (previous run completed).

4. **Sequential incremental (workers=1):** No watermark table involved.
   `start_tid` passed to `_copyTransactionsFrom_sequential` →
   `other.iterator(start=start_tid)`. Existing behavior, no change needed.

5. **`object_state` HF conflict on `zoid`:** In HF mode, `object_state` is
   keyed by `zoid` alone (not `(zoid, tid)`). During resume, an OID may appear
   in multiple re-processed transactions (e.g. T5 wrote OID 100, T9 also wrote
   OID 100). T5's re-insert hits the existing row, then T9 must overwrite it.
   `DO NOTHING` would skip both — wrong. HF mode needs **upsert**:

   ```sql
   ON CONFLICT (zoid) DO UPDATE SET
       tid = EXCLUDED.tid,
       class_mod = EXCLUDED.class_mod,
       class_name = EXCLUDED.class_name,
       state = EXCLUDED.state,
       state_size = EXCLUDED.state_size,
       refs = EXCLUDED.refs
   ```

   Safe because dispatch order matches source order and OID dependency tracking
   serializes writes to the same OID (T9 waits for T5's worker to complete).

   The conflict table in section 5 above is updated accordingly:

   | Table | PK | Conflict clause |
   |---|---|---|
   | `object_state` (HF) | `zoid` | `ON CONFLICT (zoid) DO UPDATE SET ...` (upsert) |

6. **Worker error during resume:** Same as fresh import — main thread aborts,
   watermark reflects last contiguous success. Next resume picks up from there.

## Testing strategy

### zodb-pgjsonb

- Unit test: watermark table lifecycle (create, read, advance, drop).
- Unit test: `_write_prepared_transaction` with `idempotent=True` — duplicate
  inserts succeed without error.
- Integration test: parallel copy with simulated interruption (e.g. raise after
  N transactions), verify watermark value, resume and verify completeness.
- Integration test: `copyTransactionsFrom(source, workers=2, start_tid=X)` on a
  partially-copied database.

### zodb-convert

- Unit test: `_try_parallel_delegation` passes `start_tid`.
- Unit test: `copy_transactions` with `workers>1` and `start_tid` set delegates
  (no longer skips).
- Integration test (if PG available): end-to-end `--incremental -w 2`.
