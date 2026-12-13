# Aliquot Cycle Explorer

[![tests](https://github.com/CaiNowicki/PerfectNumbers/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/CaiNowicki/PerfectNumbers/actions/workflows/tests.yml)

An exploration of **perfect numbers, amicable pairs and sociable cycles**,
and of how the choice of algorithm decides how far a search can go.

This project began as an independent exploration of perfect numbers and
aliquot sequences in Google Colab. As the searches grew more computationally
demanding, I experimented with caching, divisor sieves, prime factorization
and persistent checkpoints to improve performance. I then refactored the
notebook into a tested Python package and command-line application, with
the help of AI-assisted development tools. [Development
history](#development-history) separates the two phases.

## Development history

### Original research: the Colab notebook

The original notebook is preserved in
[`notebooks/exploration.ipynb`](notebooks/exploration.ipynb), with its
outputs, as a record of the experimentation. Each cell is one attempt to push
the search further:

- trial division up to √n, then memoising divisor sets between numbers;
- a divisor-sum sieve extended in chunks as the search advanced;
- a smallest-prime-factor table, which found the fifth perfect number,
  33,550,336, in under a minute, followed by a bounded search for an odd
  perfect number that ran past 300 million;
- following aliquot sequences from every starting value to find amicable
  pairs and sociable cycles, including Poulet's 28-member cycle at 14316;
- checkpointing the divisor table and search state to Google Drive, so
  multi-hour searches could survive Colab disconnects.

### Refactoring: from notebook to package

I then used [Claude Code](https://claude.com/claude-code), an AI coding
assistant, to restructure the notebook into this repository, directing the
work and reviewing the results. That phase is recorded step by step in
[`CHANGELOG.md`](CHANGELOG.md) and the commit history. It included:

- consolidating functions that were redefined across cells into one
  implementation per algorithm, all with the same s(n) interface;
- fixing problems in the original code: unbounded loops, sequences that left
  the table being reported the same way as ones that terminated, the final
  search block overrunning its limit, and checkpoint files that could get
  out of step with each other;
- adding the test suite, continuous integration, the benchmark harness, the
  command-line interface and this documentation.

The notebook's code cells are unchanged apart from an introductory note, so
the original experimentation stays distinct from the later engineering work.

## Design decisions

[`docs/design-decisions.md`](docs/design-decisions.md) gives the
architectural reasoning in one place:

- why the tables are typed arrays rather than lists of Python integers
  (8.5 vs 37.5 bytes per entry, which decides whether a 200-million search
  fits in memory);
- why five algorithms are kept instead of one optimized implementation;
- why checkpoints are raw files and JSON rather than a database.

## Teaching notebook

[`notebooks/when-is-a-faster-algorithm-faster.ipynb`](notebooks/when-is-a-faster-algorithm-faster.ipynb)
turns the benchmark into a lesson, *When Is a Faster Algorithm Actually
Faster?* Students:

1. predict which divisor algorithm will perform best;
2. run each one on increasingly large input ranges;
3. compare the observed times with their predictions;
4. find out why caching performed poorly, by counting cache hits in a sweep
   (zero) and then building a workload where caching wins (about 10x);
5. calculate when preprocessing is worthwhile, from the break-even number
   of queries for building a sieve;
6. fit log-log slopes and relate them to the asymptotic complexity,
   including where the two disagree.

It runs in about a minute, locally or in
[Colab](https://colab.research.google.com/github/CaiNowicki/PerfectNumbers/blob/main/notebooks/when-is-a-faster-algorithm-faster.ipynb),
and is committed without outputs so students make their predictions before
seeing results.

## Quick start

Python 3.10 or newer. The `aliquot` package uses only the standard library;
`requirements.txt` adds pytest and matplotlib for the tests and graphs.

```bash
git clone https://github.com/CaiNowicki/PerfectNumbers.git
cd PerfectNumbers
python -m pip install -r requirements.txt
python -m pytest -q
```

GitHub Actions runs the test suite on Python 3.10, 3.12 and 3.14 for every
push and pull request, then smoke-tests the CLI. The badge above shows the
latest result on `main`.

```bash
python -m aliquot perfect --limit 100000
python -m aliquot sequence --start 220
python -m aliquot cycles --limit 100000
python -m aliquot benchmark --limit 10000
```

```
$ python -m aliquot sequence --start 220
Starting value: 220
Sequence: 220 → 284 → 220
Cycle length: 2
Classification: Amicable pair
```

## The mathematics

The **aliquot sum** s(n) is the sum of the *proper* divisors of n: every
positive divisor except n itself. For example, s(12) = 1 + 2 + 3 + 4 + 6 = 16.
By convention s(1) = 0.

Applying s repeatedly gives the **aliquot sequence** n, s(n), s(s(n)), …

- A **perfect number** satisfies s(n) = n: a cycle of length 1.
  6 = 1 + 2 + 3, and 28 = 1 + 2 + 4 + 7 + 14. Every even perfect number has
  the form 2^(p−1)(2^p − 1) with 2^p − 1 prime (Euclid–Euler). No odd perfect
  number is known, and none has been proven impossible.
- An **amicable pair** is two numbers that map to each other:
  s(220) = 284 and s(284) = 220. A cycle of length 2.
- A **sociable cycle** has length 3 or more. The smallest is the 5-cycle
  12496 → 14288 → 15472 → 14536 → 14264 → 12496, and Poulet's 28-cycle
  starts at 14316.

Most sequences end at 0: any prime p goes p → 1 → 0. Some reach a cycle
they're not part of (562 → 284 → 220 → 284 …). For some, such as 276, nobody
knows whether they end at all.

## Algorithms

Every implementation computes the same thing, s(n) with s(0) = s(1) = 0, so
they can be swapped and checked against each other.

All functions share one **domain: the non-negative integers**. A negative
value raises `ValueError`, and a non-integer (a `float`, `str` or `bool`)
raises `TypeError`. Asking a table-based function for an n beyond its table
raises a `ValueError` that names the table's range, instead of an
`IndexError` from inside the array.

| Function | Approach | Approximate cost |
|---|---|---|
| `proper_divisor_sum_naive(n)` | try every d < n | O(n) per integer |
| `proper_divisor_sum_sqrt(n)` | try d ≤ √n, add d and n/d | O(√n) per integer |
| `proper_divisor_sum_cached(n, cache)` | sqrt search, memoising divisor sets | O(√n) per integer, plus memory |
| `build_divisor_sum_sieve(N)`, then `table[n]` | add each d to all of its multiples | O(N log N) for the whole table, O(1) per query |
| `build_spf_table(N)`, then `proper_divisor_sum_spf(n, spf)` | smallest-prime-factor sieve, then σ(n) from the factorisation | O(N log log N) to build, O(log n) per query |

The table-based methods split into **construction** (`build_*`) and
**query** steps, and the benchmark times them separately.

### Why try several approaches?

The notebook's first goal was to find perfect numbers, so it began with the
obvious per-number test. Hunting for cycles means evaluating s(n) for
*millions of consecutive* n, and following sequences that revisit the same
values. That changes which algorithm is best:

- **For one integer**, the √n search is hard to beat. It needs no setup and
  works for any n you can loop to √n, far beyond what fits in a table.
- **For every integer up to N**, the per-number methods repeat work. The
  √n search costs about ⅔·N^1.5 divisions in total, and each n's divisors
  are found separately, even though the divisor d occurs in N/d of the
  numbers. The sieve turns this around: each d visits only its multiples,
  so the whole table costs N·(1 + ½ + ⅓ + …) ≈ N ln N additions, and every
  later lookup, including the repeated lookups when following a sequence,
  is a single array access.
- **The SPF table** sits between them. It's cheaper to build and half the
  size of the divisor-sum table (4 bytes per entry instead of 8), but each
  query has to factorise n. It also gives you the factorisation itself.
- **The cached method** illustrates a trap. Memoising divisor sets only helps
  when the same n is asked for twice, and a range sweep never repeats, so
  you pay for the memory without saving any work.

## Benchmark results

Each method computed s(n) for every n from 1 to N, at N = 100, 1,000,
10,000, 100,000 and 1,000,000. Python 3.14 on a laptop, recorded in
[`results/benchmark_results.md`](results/benchmark_results.md).

Correctness was checked two ways, and both passed. Every method's output
was compared with an independent implementation: square-root trial
division, or the naive search when checking square-root itself. The check
covered every value up to N = 100,000 (10,000 against naive) and a fixed,
seeded random sample at larger N. Separately, all the methods that ran at a
given size produced identical output.

![Time vs N](results/benchmark_time.png)

| Method | N = 10,000 | N = 100,000 | N = 1,000,000 | Values/s at largest N |
|---|--:|--:|--:|--:|
| naive | 3.08 s | skipped (~320 s projected) | skipped | 3,200 |
| sqrt | 0.043 s | 1.20 s | 44.5 s | 22,500 |
| cached sqrt | 0.099 s | 2.11 s | 62.8 s | 15,900 |
| sieve (build + lookups) | 0.015 s | 0.172 s | 3.06 s (build 2.53 s) | 327,000 |
| SPF (build + factorise) | 0.016 s | 0.156 s | 1.89 s (build 0.24 s) | 530,000 |

![Memory vs N](results/benchmark_memory.png)

| Peak traced memory | N = 100,000 | N = 1,000,000 |
|---|--:|--:|
| naive / sqrt (output buffer only) | 1.6 MB | 15.7 MB |
| SPF | 2.0 MB | 19.6 MB |
| sieve | 2.4 MB | 23.8 MB |
| cached sqrt | 74.9 MB | 842 MB |

Every method writes its answers into the same 8-byte-per-entry output
buffer, which explains the ~16 MB baseline at N = 1,000,000. The naive and
sqrt lines coincide on the memory graph. The table cost is the difference
from that baseline: about 4 MB for SPF (4 bytes per entry) and 8 MB for the
sieve (8 bytes per entry).

### Interpretation

- **The slopes match the theory.** On the log-log graph, naive rises with
  slope ≈ 2 (N integers × O(n) each), sqrt with slope ≈ 1.5, and both table
  methods with slope ≈ 1. Between 100,000 and 1,000,000, sqrt slows by 37x
  (N^1.5 predicts 32x), while the sieve slows by 18x. That's closer to the
  12x that N log N predicts than to sqrt's growth, with the remainder coming
  from constant factors that only show at large tables.
- **The fastest method for one integer is not the fastest for a range.**
  For a single s(n), sqrt does about √n divisions with no setup. Building a
  table up to n just to read one entry would be absurd. For all of 1..N,
  the per-integer work adds up to O(N^1.5), while the tables share their
  work across numbers. At a million values, SPF is 24x faster than sqrt.
- **Build vs query.** The sieve spends most of its time building (2.53 s of
  3.06 s), and then a million lookups cost 0.53 s. Most of that lookup cost
  is the public function's input validation, not the array read. SPF builds
  in 0.24 s, but each query factorises n, so a million queries cost 1.64 s.
  For a single sweep SPF wins. Cycle hunting follows sequences that look up the
  same values over and over, so the per-query cost dominates and the sieve
  becomes the better choice. That's why `find_cycles` and the hunt use it.
- **Caching made it worse.** The cached method was slower than plain sqrt
  at every size and used over 50x more memory (842 MB vs 15.7 MB at
  N = 1,000,000), because a sweep over consecutive
  integers never asks for the same n twice.

### Incremental extension vs one-shot construction

The hunt grows the sieve in chunks instead of building it all at once.
`extend_divisor_sums` has to revisit every d ≤ N/2 to find its first
multiple in the new range. That extra loop, roughly k·N/4 iterations for k
chunks, is overhead the one-shot sieve doesn't have:

| Growing to N = 1,000,000 | Seconds | vs one-shot |
|---|--:|--:|
| one-shot `build_divisor_sum_sieve` | 2.54 | 1.00x |
| 1 extension | 2.58 | 1.02x |
| 10 extensions | 2.83 | 1.12x |
| 100 extensions | 10.01 | 3.94x |

A few large extensions cost little, but many small ones make construction
roughly quadratic. This explains a result in the original notebook: cell 3
grew its sieve 10,000 numbers at a time and was still crawling past 5
million after several minutes, while cell 4's SPF approach reached the
perfect number 33,550,336 in 52 seconds. The hunt therefore extends in large
chunks (50 million by default).

## How cycle detection works

`trace_sequence(start, s, max_steps, max_value)` walks the sequence and
records each value's position in a dictionary. It stops in one of four ways:

| Outcome | Meaning |
|---|---|
| `TERMINATED` | reached 0 |
| `CYCLE` | reached a value seen before; the values from its first occurrence onward form the cycle |
| `MAX_STEPS` | visited `max_steps` distinct values without resolving |
| `OUT_OF_RANGE` | reached a value above `max_value` (for a table, its size) |

The last two are deliberately separate from the first two. Running out of
steps or table means *we don't know*, not *there is no cycle*. The original
notebook returned `None` for all of these cases, so a sequence that left the
table looked the same as one that ended at 0.

Cycles are **normalised** by rotating them to start at their smallest
member, so 284 → 220 and 220 → 284 are the same cycle `(220, 284)` and
duplicates collapse in a set.

`find_cycles(limit)` follows every start from 1 to `limit` over a sieve
table and returns the cycles plus a count of each outcome. Any cycle whose
smallest member is at most `limit` and whose members all fit in the table is
guaranteed to be found, because each member is itself one of the starts.

## Long searches and checkpointing

`hunt_sociable_cycles(max_limit, checkpoint_dir=...)`, also available as
`python -m aliquot hunt`, is an **opt-in advanced mode** for runs that take
hours. It scans starts in blocks and grows the divisor table in large chunks
only when a block needs it. It never grows the table past `max_limit`, and
it clamps the final block to `max_limit`.

With a checkpoint directory, it saves after every table extension and every
block, and a later run resumes from the saved position. To keep the table and
state consistent through a crash or a Colab disconnect:

1. Each file is written to a temporary name, `fsync`ed, then atomically renamed.
2. The table is committed **before** the state. Interrupting between the two
   leaves a longer table with an older state, which is safe because s(n)
   never changes. The resumed run simply has some table already built.
3. The state records the number of table entries it needs, plus the byte
   order and a format version. Loading refuses a state whose table is
   missing, too short or truncated, rather than resuming from inconsistent
   data. A test simulates this crash and checks that the resumed run matches
   an uninterrupted one.

**Resuming requires the same search semantics.** Whether a start counts as
"unresolved" depends on `max_steps`, and on how large the table was when
that start was followed. Table size depends on `scan_block_size`,
`growth_chunk` and `max_limit`. The checkpoint stores these parameters, and
resuming with a different `max_steps`, `scan_block_size` or `growth_chunk`,
or a lower `max_limit`, raises `IncompatibleCheckpointError`. Without this
check, the saved and new counts would silently mix two definitions of
unresolved.

**Raising `max_limit` continues the scan but does not revisit earlier
starts.** A start already recorded as out of range under the smaller table
stays counted that way, even though the larger table might now resolve it.
`limit_history` in the saved state records which starts were scanned under
which limit. To reclassify every start against the larger table, run a new
hunt in a fresh checkpoint directory.

On Colab, mount Drive and pass a Drive folder as the checkpoint directory:

```python
from google.colab import drive
drive.mount("/content/drive")

from aliquot import hunt_sociable_cycles
hunt_sociable_cycles(max_limit=200_000_000, checkpoint_dir="/content/drive/MyDrive/aliquot")
```

The divisor table takes 8 bytes per number: 200 million needs about 1.6 GB of
RAM and the same on disk.

## Limitations of bounded searches

Everything here is a **finite computation**, and its conclusions only hold
within its bounds.

- **No odd perfect numbers up to N is not a proof.** The notebook once ran an
  "odd perfect number hunt" past 300 million. Finding nothing there says
  nothing about larger numbers, and published searches have already ruled out
  odd perfect numbers below 10^1500 by much stronger methods. This package
  doesn't try to find new perfect numbers.
- **Unresolved starts are unknown, not cycle-free.** A sequence that leaves
  the table or exceeds `max_steps` might terminate, might enter a cycle with
  members above the limit, or might grow forever. `find_cycles` and the CLI
  report how many starts ended this way. With `cycles --limit 100000`, about
  21% of starts leave a 1,000,000 table, including the famous open case 276.
- **Pure Python is slow.** A 200 million table takes minutes to build and
  about 1.6 GB of memory. The code favours clarity and verifiability over
  speed. It has no native extensions, parallelism or GPU code.

## Repository layout

```
aliquot/
  divisors.py        naive, sqrt and cached per-integer s(n)
  sieve.py           divisor-sum sieve, incremental extension
  factorization.py   SPF table, factorisation, s(n) via sigma(n)
  cycles.py          sequence tracing, cycle detection, bounded and resumable searches
  checkpoint.py      consistent table + state checkpoints
  benchmark.py       timing and memory harness shared by CLI and script
  cli.py             python -m aliquot ...
tests/               pytest suite
benchmarks/          compare_algorithms.py: full benchmark, tables and graphs
notebooks/           the original Colab notebook, kept as an exploration record
results/             committed benchmark outputs; checkpoints/ is git-ignored
```

## Reproducing the benchmarks

```bash
python benchmarks/compare_algorithms.py           # N = 100 ... 1,000,000, about 15 minutes
python benchmarks/compare_algorithms.py --quick   # N up to 10,000
```

This rewrites `results/benchmark_results.{json,md}` and the two graphs.
Absolute times depend on the machine and Python version. The *ratios*
between methods and the *slopes* on the log-log graphs are what should
reproduce. Every run also checks that all methods produce identical
results.
