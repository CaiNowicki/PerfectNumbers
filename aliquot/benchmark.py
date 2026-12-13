"""Benchmark the s(n) algorithms over 1..N for growing N.

Every method goes through the same two phases:

* ``build(N)``      - precomputation (nothing, an empty cache, or a table);
* ``query(n, ctx)`` - compute s(n) for each n in 1..N, written into an
  ``array('Q')``, so all methods do the same bookkeeping.

Timing uses ``time.perf_counter()`` without tracing; peak memory is measured
in a separate run under ``tracemalloc`` (which slows code down, so it must not
share a run with the timings). Small sizes are repeated and the median kept.
A method is skipped at the next size once its projected time exceeds the
budget, judged from the growth rate it showed so far.
"""

import math
import platform
import statistics
import sys
import time
import tracemalloc
from array import array
from dataclasses import asdict, dataclass
from typing import Any, Callable, Optional

from .divisors import proper_divisor_sum_cached, proper_divisor_sum_naive, proper_divisor_sum_sqrt
from .factorization import build_spf_table, proper_divisor_sum_spf
from .sieve import build_divisor_sum_sieve, extend_divisor_sums, new_divisor_table, proper_divisor_sum_sieve

DEFAULT_SIZES = (100, 1_000, 10_000, 100_000, 1_000_000)


@dataclass(frozen=True)
class Method:
    name: str
    build: Callable[[int], Any]
    query: Callable[[int, Any], int]
    cost: str


METHODS = [
    Method("naive", lambda N: None, lambda n, _: proper_divisor_sum_naive(n), "O(n) per integer"),
    Method("sqrt", lambda N: None, lambda n, _: proper_divisor_sum_sqrt(n), "O(sqrt n) per integer"),
    Method("cached", lambda N: {}, proper_divisor_sum_cached, "O(sqrt n) per integer + memo"),
    Method("sieve", build_divisor_sum_sieve, proper_divisor_sum_sieve, "O(N log N) build, O(1) query"),
    Method("spf", build_spf_table, proper_divisor_sum_spf, "O(N log log N) build, O(log n) query"),
]
METHODS_BY_NAME = {m.name: m for m in METHODS}


@dataclass
class Measurement:
    method: str
    size: int
    repeats: int
    build_seconds: float
    query_seconds: float
    total_seconds: float
    values_per_second: float
    peak_memory_bytes: Optional[int]
    matches_reference: Optional[bool]


def _run(method: Method, size: int) -> tuple[float, float, array]:
    t0 = time.perf_counter()
    ctx = method.build(size)
    t1 = time.perf_counter()
    out = array("Q", bytes(8 * (size + 1)))
    query = method.query
    for n in range(1, size + 1):
        out[n] = query(n, ctx)
    t2 = time.perf_counter()
    return t1 - t0, t2 - t1, out


def _peak_memory(method: Method, size: int) -> int:
    tracemalloc.start()
    try:
        tracemalloc.reset_peak()
        _run(method, size)
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def _repeats_for(first_total: float) -> int:
    if first_total < 0.2:
        return 7
    if first_total < 2.0:
        return 5
    if first_total < 10.0:
        return 3
    return 1


def run_benchmarks(
    sizes=DEFAULT_SIZES,
    methods=METHODS,
    budget_seconds: float = 60.0,
    measure_memory: bool = True,
    log: Optional[Callable[[str], None]] = print,
) -> list[Measurement]:
    """Measure every method at every size, skipping a method once it is projected to exceed the budget."""
    say = log or (lambda _msg: None)
    results: list[Measurement] = []
    history: dict[str, list[tuple[int, float]]] = {m.name: [] for m in methods}
    skipped: set[str] = set()

    for size in sizes:
        reference: Optional[array] = None
        for method in methods:
            if method.name in skipped:
                continue
            projected = _project(history[method.name], size)
            if projected is not None and projected > budget_seconds:
                say(f"  skip {method.name} at N={size:,} (projected {projected:,.0f}s > budget)")
                skipped.add(method.name)
                continue

            build_s, query_s, out = _run(method, size)
            repeats = _repeats_for(build_s + query_s)
            builds, queries = [build_s], [query_s]
            for _ in range(repeats - 1):
                b, q, _ = _run(method, size)
                builds.append(b)
                queries.append(q)
            build_med = statistics.median(builds)
            query_med = statistics.median(queries)
            total = build_med + query_med

            if reference is None:
                reference = out
            matches = out == reference

            peak = _peak_memory(method, size) if measure_memory else None
            m = Measurement(
                method=method.name,
                size=size,
                repeats=repeats,
                build_seconds=build_med,
                query_seconds=query_med,
                total_seconds=total,
                values_per_second=size / total if total else math.inf,
                peak_memory_bytes=peak,
                matches_reference=matches,
            )
            results.append(m)
            history[method.name].append((size, total))
            say(format_row(m))
    return results


def _project(history: list[tuple[int, float]], size: int) -> Optional[float]:
    """Extrapolate a method's time to ``size`` from its last two measurements."""
    if not history:
        return None
    n1, t1 = history[-1]
    if len(history) >= 2:
        n0, t0 = history[-2]
        exponent = math.log(max(t1, 1e-9) / max(t0, 1e-9)) / math.log(n1 / n0)
        exponent = min(max(exponent, 1.0), 2.5)
    else:
        exponent = 2.0
    return t1 * (size / n1) ** exponent


def measure_extension_overhead(
    size: int = 1_000_000, chunk_counts=(1, 10, 100), repeats: int = 3
) -> list[dict]:
    """Time growing the sieve to ``size`` in k equal chunks, against one-shot construction."""
    rows = []
    one_shot = statistics.median(
        _time(lambda: build_divisor_sum_sieve(size)) for _ in range(repeats)
    )
    rows.append({"chunks": 0, "label": "one-shot build", "seconds": one_shot, "overhead": 1.0})
    reference = build_divisor_sum_sieve(size)

    for k in chunk_counts:
        def grow():
            table = new_divisor_table()
            limit = 1
            for i in range(1, k + 1):
                new_limit = max(size * i // k, 2)
                extend_divisor_sums(table, limit, new_limit)
                limit = new_limit
            return table

        assert grow() == reference
        seconds = statistics.median(_time(grow) for _ in range(repeats))
        rows.append(
            {"chunks": k, "label": f"{k} extension(s)", "seconds": seconds, "overhead": seconds / one_shot}
        )
    return rows


def _time(fn) -> float:
    start = time.perf_counter()
    fn()
    return time.perf_counter() - start


def environment() -> dict:
    return {
        "python": sys.version.split()[0],
        "implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor() or None,
    }


def format_header() -> str:
    return (
        f"{'method':<8}{'N':>11}{'build s':>11}{'total s':>11}"
        f"{'values/s':>13}{'peak mem':>11}{'reps':>6}  same"
    )


def format_row(m: Measurement) -> str:
    mem = "-" if m.peak_memory_bytes is None else _human_bytes(m.peak_memory_bytes)
    same = {True: "yes", False: "NO", None: "-"}[m.matches_reference]
    return (
        f"{m.method:<8}{m.size:>11,}{m.build_seconds:>11.4f}{m.total_seconds:>11.4f}"
        f"{m.values_per_second:>13,.0f}{mem:>11}{m.repeats:>6}  {same}"
    )


def _human_bytes(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n} B"


def as_dicts(results: list[Measurement]) -> list[dict]:
    return [asdict(r) for r in results]
