# Changelog

Each entry records one step of turning the original Colab notebook
(`notebooks/exploration.ipynb`) into this package.

## Step 1: Package structure and consistent divisor-sum interfaces

The notebook defined several functions more than once, and they calculated
different things: some returned divisor *sets*, some the sum of *all*
divisors (sigma), and some the sum of *proper* divisors (s). The package now
has one canonical implementation per algorithm, and every one returns s(n)
with s(0) = s(1) = 0:

| Function | Source in notebook | Cost |
|---|---|---|
| `proper_divisor_sum_naive(n)` | new baseline | O(n) |
| `proper_divisor_sum_sqrt(n)` | cell 0 | O(sqrt n) |
| `proper_divisor_sum_cached(n, cache)` | cell 2 | O(sqrt n) + memo |
| `build_divisor_sum_sieve(limit)` + `table[n]` | cells 3, 7, 10 | O(N log N) build, O(1) query |
| `build_spf_table(limit)` + `proper_divisor_sum_spf(n, spf)` | cells 4, 5, 6 | O(N log log N) build, O(log n) query |

Table construction (`build_*`) is separate from querying, so the two costs
can be measured separately.

Fixes to behaviour inherited from the notebook:

- **Unbounded loops.** The perfect-number searches in cells 1, 3, 4 and 5 were
  `while True` loops. Every search now takes a limit (`perfect_numbers_up_to`,
  `find_cycles`, and `hunt_sociable_cycles(max_limit=...)`, which is required).
- **Limits vs. "no cycle".** The notebook's `follow_sequence` returned `None`
  both when a sequence reached 0 and when it ran past the table or the step
  cap. `trace_sequence` / `follow_sequence` now return a `SequenceResult`
  with one of four outcomes: `TERMINATED`, `CYCLE`, `MAX_STEPS` or
  `OUT_OF_RANGE`. Cycle searches report how many starts were unresolved.
- **Final block clamping.** The hunt clamps its last block, and every table
  extension, to `max_limit`.
- **Checkpoint consistency.** Checkpoints are written table-first, then state,
  each via fsync and atomic rename. The state records how many table entries
  it relies on, plus the byte order and a format version. `load_checkpoint`
  refuses a state whose table is missing, truncated or too short. A crash
  between the two renames leaves a longer table with an older state, which is
  safe because s(n) never changes.
- The SPF table is now an `array('I')` (4 bytes per entry) instead of a list
  of Python ints (about 36 bytes per entry).
- The persistent hunt is now an advanced mode. `find_cycles` is the default.
