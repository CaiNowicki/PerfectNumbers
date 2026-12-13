# Design decisions

This document collects the reasoning behind three architectural choices that
are otherwise scattered through the README and the code. Each section gives
the decision, the alternatives considered, and the trade-offs accepted.
Figures come from the recorded benchmark
([`results/benchmark_results.md`](../results/benchmark_results.md)) or from
the measurements described in each section (CPython 3.14, x86-64 Linux).

---

## 1. Why typed arrays instead of lists of Python integers?

**Decision.** The divisor-sum table is an `array('Q')` (unsigned 64-bit) and
the smallest-prime-factor table is an `array('I')` (unsigned 32-bit), both
from the standard-library `array` module.

**Memory representation.** A Python `list` doesn't store numbers. It stores
8-byte pointers to separate `int` objects, each about 28–32 bytes with its
header. Only the integers −5…256 are shared, so a table of divisor sums is
almost entirely distinct objects. An `array` stores the raw machine integers
contiguously, with no per-element object.

Measured with `tracemalloc` on a filled divisor-sum table of 1,000,000
entries:

| Representation | Bytes per entry | Table up to 200 million |
|---|--:|--:|
| `list` of Python `int` | 37.5 | ≈ 7.5 GB |
| `array('Q')` | 8.5 | ≈ 1.7 GB |
| `array('I')` (SPF table) | 4.1 | ≈ 0.8 GB |

**Effect on feasibility.** A standard Google Colab runtime has about 12 GB
of RAM. With lists, a 200-million table doesn't fit alongside the
interpreter, the sequence-tracing dictionaries and the checkpoint buffers.
With arrays it fits comfortably. Memory, not time, sets the ceiling on how
far a search can go. This is the change the original notebook made between
cell 3 (a list) and cell 7 (an `array('Q')`).

**Other benefits.**
- *Serialization*: `array.tofile` / `fromfile` write and read raw bytes at
  roughly disk speed, so a checkpoint needs no encoding step (see §3).
- *Exact width*: the element size is fixed, so the file size is predictable
  (8 bytes × entries), and a truncated file is detectable because its size
  isn't a multiple of 8.

**Costs accepted.**
- *Boxing on access*: reading `table[n]` creates a new `int` object each
  time, whereas a list returns an existing one. Building the 1,000,000-entry
  sieve took 2.41 s with an array and 2.14 s with a list, about 12% slower,
  in exchange for 4.4x less memory.
- *Fixed range*: `'Q'` holds values below 2^64, which is far more than
  s(n) needs for any n that fits in memory. `'I'` caps the SPF table at
  n < 2^32, and `build_spf_table` rejects larger limits explicitly.
- *Byte order*: raw files depend on the machine's endianness, so the
  checkpoint records it and swaps on load if needed.

**Alternative not taken: NumPy.** A NumPy sieve would be one to two orders
of magnitude faster, because the inner loop becomes a vectorised slice
addition. It was left out so the package needs only the standard library,
and because the benchmark's purpose is to compare *algorithms* under the
same interpreter costs. Vectorising one method would measure NumPy rather
than the algorithm.

---

## 2. Why keep several algorithms instead of one optimized implementation?

**Decision.** The package keeps five implementations of the same function
s(n): naive, square-root, cached, sieve and SPF. All share one interface and
domain. Production paths (`find_cycles`, the hunt) use the sieve, but the
others are kept and tested.

**Reasons.**

1. **No single implementation is fastest for every workload.** The
   benchmark shows the ranking depends on how s(n) is used:
   - one integer, or a value far beyond any table: square-root trial
     division (no setup);
   - one sweep over 1..N: SPF (1.9 s at N = 1,000,000; cheap build, but
     every query factorises);
   - many repeated lookups, as when following aliquot sequences: the sieve
     (expensive build, but each later query is one array read).

   The `sequence` command uses trial division because sequences can climb
   far beyond any table, while `cycles` uses the sieve. One "optimized"
   implementation would be the wrong choice for one of these.

2. **The implementations verify each other.** With five algorithms
   computing the same values by different mathematics (divisor pairs, a
   sieve, a product over prime powers), a cross-validation test over
   n = 1..1,000 makes a shared bug very unlikely. The benchmark also checks
   every method against an independent reference: square-root trial
   division, or the naive search for the square-root method itself. A single
   implementation could only be tested against hand-computed values.

3. **Comparative analysis is the point of the project.** The slower
   methods are the evidence for the conclusions. The naive method shows
   the O(N²) slope. The cached method shows that memoisation can make a
   range sweep *slower*: it used 842 MB at N = 1,000,000 and was slower than
   plain trial division at every size. Removing them would leave the
   benchmark graphs with nothing to compare.

4. **Profiling needs separable phases.** Because table methods split into
   `build_*` and query functions, the benchmark can report construction time
   separately from query time. That split showed the sieve spends 83% of
   its time building, which is the basis for choosing it only when queries
   repeat.

**Costs accepted.** Five implementations mean more code to maintain, and a
behaviour change (such as the input-domain rules) has to be applied five
times. This is contained by one shared validation module
(`aliquot/_validation.py`) and parametrized tests that run every algorithm
through the same cases, so an inconsistency fails a test rather than going
unnoticed.

---

## 3. Why checkpoint files instead of a database?

**Decision.** A long hunt saves two files: the divisor table as raw
`array('Q')` bytes, and the search state as a small JSON document. Both are
written to a temporary file, `fsync`ed, and atomically renamed, table first.

**What is being stored.** The data has a very particular shape: one dense
array indexed by n (up to hundreds of millions of 8-byte values), plus a few
kilobytes of state (next start, parameters, outcome counts, cycles found).
Nothing is ever queried by anything except n, and the table is only useful
when it's entirely in memory, because following a sequence does millions of
random lookups per second.

**Serialization overhead.** Writing the table is a single `tofile` call:
a memory copy to disk, with no per-row encoding. In SQLite or another
database, each value would become a row with its own header and a B-tree
entry, several times the 1.6 GB of raw data at 200 million. Writing it would
mean hundreds of millions of inserts, and reading it back would mean
rebuilding the array anyway. A database would add the cost of storage
without replacing the in-memory table.

**Write frequency.** Writes come in two kinds:
- the table, after each extension: rare (every 50 million numbers by
  default) and large;
- the state, after each scanned block: frequent and tiny.

Plain files suit this pattern. The expensive write happens only when the
expensive computation that produced it has finished.

**Simplicity and recoverability.** Crash safety comes from three rules,
in about 150 lines of `aliquot/checkpoint.py`:
1. write to a temporary name, `fsync`, then atomically rename, so no file is
   ever half-written under its real name;
2. commit the table *before* the state, so after a crash between the two
   renames, the table is newer than the state. That's harmless, because
   s(n) never changes;
3. validate on load: the table must be at least as long as the state
   requires, a whole number of entries, a known format version and byte
   order, and the search parameters must match the new run.

A test simulates a crash between the two renames and checks that the
resumed search produces exactly the same results as an uninterrupted one.

**Trade-offs accepted.**
- *Transactions are hand-built.* SQLite would provide atomic multi-record
  commits for free. Here the guarantee depends on the write ordering
  above, and on the filesystem making `rename` atomic (true for local POSIX
  filesystems; network or synced folders such as Google Drive are weaker).
- *The whole table is rewritten on every extension*, rather than appending
  only the new range. That's simple and atomic, but at 200 million it means
  rewriting 1.6 GB. Appending a segment would be faster but would need a
  more careful recovery protocol.
- *Not queryable.* You can't ask "which starts were unresolved?" without
  code. The state records counts, not per-start outcomes.
- *Single writer.* Two processes sharing one checkpoint directory would
  overwrite each other. That's acceptable because the hunt is one process.

**When a database would be the better choice.** If the project stored
results from many runs, recorded the outcome of each start for later
querying, or coordinated several worker processes, then a database's
indexing, transactions and concurrency control would pay for their overhead.
For one process checkpointing one dense array, they don't.
