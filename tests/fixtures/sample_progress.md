# Progress Log

## Summary
3 iterations completed. Best score achieved in iteration 2 with vectorized merge approach. Iteration 3 attempted parallel processing but regressed on memory usage.

---

## Key Constraints Discovered
- The reference table has duplicate keys that need dedup before merge
- Parallel processing with multiprocessing exceeds the 512 MB memory constraint
- Parquet write is already fast; optimization should focus on read and transform

## Techniques Tried
| Technique | Status | Impact |
|-----------|--------|--------|
| Vectorized merge | Kept | 35% speed improvement |
| Chunked CSV reading | Kept | 10% speed improvement |
| Multiprocessing pool | Reverted | Exceeded memory limit |

---

## Iteration 1
**Action:** Replaced iterrows enrichment with pandas merge on reference table.
**Result:** Processing time dropped from 100s to 72s. All tests pass. Memory at 380 MB.
**Score:** 0.65
**Decision:** KEEP — clear improvement on primary metric.

## Iteration 2
**Action:** Added chunked CSV reading (10k rows per chunk) to reduce peak memory.
**Result:** Processing time at 65s. All tests pass. Memory down to 310 MB.
**Score:** 0.78
**Decision:** KEEP — improved both speed and memory.

## Iteration 3
**Action:** Attempted multiprocessing.Pool for parallel chunk processing.
**Result:** Processing time at 58s but memory spiked to 620 MB (over 512 MB limit).
**Score:** 0.45
**Decision:** REVERT — memory constraint violated.

---

**Last Iteration:** 3
**Total Time Spent:** 18 minutes
**Compute Used:** 31
**Status:** In progress
