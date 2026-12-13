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

## Step 2: Command-line interface and benchmark harness

`python -m aliquot` now has five subcommands, built on `argparse`:

```
python -m aliquot perfect --limit 100000
python -m aliquot sequence --start 220
python -m aliquot cycles --limit 100000
python -m aliquot benchmark --limit 10000
python -m aliquot hunt --max-limit 200000000      # advanced, resumable
```

- `sequence` reports one of four outcomes: termination at 0, a cycle (perfect,
  amicable, sociable, or "enters" a cycle it isn't part of), max-step
  exhaustion, or a value above `--max-value`. Undetermined sequences exit
  with status 2, so scripts can tell them apart.
- `cycles` builds a divisor table (10x the limit by default) and lists every
  cycle whose smallest member is within the limit. It also reports how many
  starts left the table or hit the step cap, rather than counting them as
  "no cycle".
- `perfect` says explicitly that finding no odd perfect numbers up to a limit
  is a bounded check, not a proof.
- `hunt` is the persistent, checkpointed search. It's opt-in and needs
  `--max-limit`.

`aliquot/benchmark.py` runs every method through the same build/query
interface. It records build time and total time separately (median of
repeated runs), throughput, and peak memory (a separate `tracemalloc` run, so
tracing doesn't distort the timings), and checks that all methods agree. A
method is skipped at the next size once its projected time, extrapolated from
its observed growth, exceeds the budget.

## Step 3: Test suite

98 pytest tests at this step (`pytest`, or `pytest -m "not slow"` to skip the ~2 s
28-cycle test).

- **`test_divisors.py`**: a parametrized fixture runs every algorithm (naive,
  sqrt, cached, sieve, SPF) against the known values 1->0, 2->1, 12->16,
  16->15, 28->28, 220->284 and 284->220. A cross-validation test compares all
  five against the naive baseline for every n from 1 through 1,000. Other
  tests check that incremental sieve growth matches one-shot construction,
  that `max_limit` clamping works, and that the SPF table is correct.
- **`test_cycles.py`**: covers 7 (terminates), 6 and 28 (perfect),
  220 -> (220, 284), 284 -> (220, 284) after normalisation, and 12496 (the
  five-member sociable cycle). The table-based and trial-division sequence
  tracers must agree. Out-of-range and max-step outcomes are reported, not
  treated as "no cycle". The hunt's final block is clamped (10,007 with
  1,000-wide blocks scans each start exactly once).
- **`test_checkpoint.py`**: round trips, byte-order swapping, and rejection
  of missing, short, truncated or unknown-version checkpoints. A simulated
  crash between committing the table and the state leaves a pair that
  resumes to exactly the same results as an uninterrupted run.
- **`test_cli.py`**: checks every subcommand, including the exact `sequence`
  output for 220 and the exit status for undetermined sequences.

## Step 4: Benchmark script and recorded results

`benchmarks/compare_algorithms.py` runs every method at
N = 100, 1,000, 10,000, 100,000 and 1,000,000. It records:

- precomputation (table build) time and total time, as medians of up to 7
  runs for small N;
- values processed per second;
- peak memory, from a separate run under `tracemalloc`;
- whether each method's output equals the first method's.

It writes `results/benchmark_results.{json,md}` and two log-log graphs,
`results/benchmark_time.png` and `results/benchmark_memory.png`. A second
measurement compares growing the sieve to 1,000,000 in 1, 10 or 100 chunks
against building it in one go.

Methods that would take too long are skipped: naive was dropped from
N = 100,000 onward (projected at about 400 s). The projection extrapolates
each method's observed growth rate, so a method can still overshoot the
budget somewhat. Cached sqrt took 64 s at N = 1,000,000 against a 60 s
budget. All methods produced identical results at every size measured.

## Step 5: README

Rewrote the README to explain the engineering decisions:

- the mathematics: perfect numbers, amicable pairs, sociable cycles;
- why several algorithms were explored, and the cost of each;
- the benchmark results with both graphs, and how to read them: the slopes
  match O(N²), O(N^1.5) and roughly O(N log N); the sieve spends its time
  building and SPF spends its time querying; caching hurt;
- why the fastest method for one integer isn't the fastest for millions
  of consecutive integers;
- incremental sieve extension overhead (4.5x with 100 chunks), which
  explains why the notebook's chunked sieve in cell 3 crawled;
- how cycle detection and its four outcomes work;
- how checkpoints stay consistent through interruptions;
- the limits of bounded searches, including that not finding an odd
  perfect number below some N proves nothing.

## Step 6: Development history in the README

The README now opens with the project's motivation, and a new **Development
history** section separates the two phases of the work: the original
experimentation in Colab (caching, chunked sieves, SPF factorization, the
bounded odd-perfect search, cycle hunting and Drive checkpoints), and the
later AI-assisted refactoring into a tested package with Claude Code.

## Step 7: Hunt resumes only with compatible search parameters

Before this step, resuming a hunt restored the saved position, cycles and
outcome counts, but accepted any `max_steps`. A run checkpointed with
`max_steps=100` and resumed with `max_steps=10000` would have added counts
made under two different definitions of "unresolved".

Every parameter that affects how a start is classified is now saved in the
checkpoint and checked on resume:

- `max_steps` sets the step cap;
- `scan_block_size` and `growth_chunk` decide how large the divisor table is
  when each start is followed, and so which sequences count as out of range;
- `max_limit` may be raised to continue the scan, but never lowered.

A mismatch raises `IncompatibleCheckpointError` (a `CheckpointError`) and
names each differing parameter, without touching the checkpoint. The `hunt`
command prints it as an error and exits with status 1. The checkpoint format
version is now 2.

Raising `max_limit` continues the scan from where it stopped, but does not
revisit earlier starts. The new `limit_history` field records which starts
were scanned under which limit, and the README explains this. New tests
cover each incompatible parameter, an unchanged checkpoint after a refused
resume, continuation with a higher limit, and the CLI error.

## Step 8: One input domain for the whole library

The CLI validated its integers, but the library did not:
`proper_divisor_sum_spf(-5, spf)` returned 0, other functions treated
negative numbers as a boundary case, and a value beyond an SPF or sieve table
raised a bare `IndexError`. The library now follows option A: the domain is
explicitly the non-negative integers, enforced the same way everywhere
through `aliquot/_validation.py`.

- Negative values raise `ValueError`. Non-integers, including `float`, `str`
  and `bool`, raise `TypeError`. Integer-like objects such as NumPy integers
  are accepted via `operator.index`.
- `proper_divisor_sum_sieve`, `proper_divisor_sum_spf`, `divisor_sum_spf` and
  `factorize` raise `ValueError` naming the table's range when n is beyond it.
  `divisor_sum_spf` and `factorize` also reject 0, for which sigma(n) and the
  factorisation are undefined.
- `build_divisor_sum_sieve` and `build_spf_table` reject negative limits. A
  limit of 0 still builds the minimal table covering 0 and 1.
- `perfect_numbers_up_to`, `find_cycles` and `trace_sequence` validate their
  inputs the same way. `follow_sequence` reports a start beyond its table as
  `OUT_OF_RANGE`, consistent with every other value the table can't evaluate.
- The benchmark's sieve method now uses `proper_divisor_sum_sieve`, so both
  table methods pay the same validation cost per query.

New tests run every algorithm against negative values, non-integers and 0,
and check that every table-based function raises `ValueError` for an
undersized table.

## Step 9: Design-decisions document

`docs/design-decisions.md` consolidates reasoning that was scattered across
the README and code into three questions, each with alternatives and
trade-offs:

1. **Why typed arrays instead of lists of Python integers?** Measured: a
   filled 1,000,000-entry divisor table takes 37.5 bytes per entry as a list
   and 8.5 as `array('Q')`, about 7.5 GB vs 1.7 GB at 200 million. That
   difference decides whether the search fits in a Colab runtime. It also
   covers raw-byte serialization, the ~12% boxing cost on access, the
   fixed-width limits, and why NumPy wasn't used.
2. **Why keep separate algorithms?** No single implementation is fastest for
   every workload; the implementations verify each other; the slower methods
   are the evidence for the comparative analysis; and the build/query split
   makes the profiling possible.
3. **Why checkpoint files rather than a database?** The shape of the data
   (one dense array plus kilobytes of state), serialization overhead, write
   frequency, crash safety with hand-built ordering, and the trade-offs
   accepted, including the full-table rewrite and the single writer. Also
   when a database *would* be the better choice.

## Step 10: Teaching notebook

`notebooks/when-is-a-faster-algorithm-faster.ipynb` is a self-contained
lesson built on the package. Students predict a ranking of the five
algorithms, verify that they agree, measure them on N = 100 to 100,000, and
compare the results with their predictions. They then investigate:

- **why caching lost**: a counting cache shows 0 hits in a sweep, and a
  workload of repeated queries makes the same cache about 10x faster;
- **when preprocessing pays**: break-even analysis of building a sieve
  versus answering queries directly, with a plot over the number of
  queries;
- **asymptotics vs measurement**: least-squares slopes on log-log axes,
  compared with the theory (measured ≈2.1, 1.4 and ≈1.0 against 2, 1.5
  and ≈1).

Discussion prompts follow each section. The notebook runs end to end in
about 45 s (checked with `nbclient`), works in Colab (it clones the
repository), and is committed without outputs.

## Step 11: Honest benchmark verification

The benchmark used the first method to run at each size as its reference.
That had two flaws. When slow methods were skipped at larger sizes, the
reference silently changed. And with a single method selected
(`--methods spf`), the output still said "all methods produced identical
results", although nothing had been compared.

Two checks are now reported separately:

- **Reference check** (every row): each method's output is compared with an
  independent implementation, square-root trial division; the sqrt method
  itself is checked against the naive search. Values are compared in full up
  to N = 100,000 (10,000 for the naive reference); above that, a seeded
  random sample of 1,000 values plus both endpoints (50 for naive).
- **Cross-method agreement**: recorded only where two or more methods ran at
  a size; otherwise `None`.

With one method selected, the output now reads "Cross-algorithm comparison
was not performed because only one method was selected." Sizes where
skipping left a single method are named as having no cross-check. The exit
status is non-zero if a reference check fails or methods disagree. New tests
in `tests/test_benchmark.py` use a deliberately wrong method to show that a
failure is caught even when it's the only method.

## Step 12: Continuous integration

`.github/workflows/tests.yml` runs on every push to `main`, every pull
request, and on demand. On Python 3.10 (the oldest supported version), 3.12
and 3.14 (current), it installs `requirements.txt`, runs
`python -m pytest -q`, and smoke-tests the CLI commands. A status badge at
the top of the README shows the latest result on `main`.

## Step 13: Benchmark results regenerated with the new verification

- The summary now states exactly what was checked against which reference.
  An earlier draft claimed sampling "at N=100,000" for every method, when
  only the sqrt method (whose naive reference is compared in full only up
  to 10,000) was sampled there.
- The full benchmark script's default budget is now 120 s instead of 60 s.
  At 60 s, the cached method at N = 1,000,000 (about 63 s) was run or
  skipped depending on small timing variations, so committed results
  weren't reproducible. At 120 s it always runs, and naive (projected at
  300+ s from N = 100,000) is always skipped.
- Results were regenerated on an otherwise idle machine. An intermediate
  run was discarded because other work ran alongside it and inflated its
  timings.
- README and design-doc figures were updated. A notable change: sieve
  lookups now cost 0.53 s per million instead of 0.15 s, because the
  benchmark goes through the validated public `proper_divisor_sum_sieve`
  (step 8). The validation costs more than the array read itself.
