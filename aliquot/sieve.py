"""Divisor-sum sieve: a table with s(n) for every n up to a limit.

``table[n]`` is s(n), the sum of the proper divisors of n. Building the table
adds each d to all of its multiples, which costs about N * ln N additions for
the whole range (O(N log N)), after which every query is one array lookup.

The table is an ``array('Q')``: 8 bytes per entry (200 million -> ~1.6 GB). It
can be grown in place with :func:`extend_divisor_sums`, which is how the long
hunt avoids building everything up front.
"""

import time
from array import array
from typing import Callable, Optional

from ._validation import non_negative_int, within_table

Logger = Optional[Callable[[str], None]]


def new_divisor_table() -> array:
    """Return a table covering n = 0 and n = 1 (both have s(n) = 0)."""
    return array("Q", [0, 0])


def table_limit(table: array) -> int:
    """Largest n the table covers."""
    return len(table) - 1


def build_divisor_sum_sieve(limit: int) -> array:
    """Return a table with ``table[n] == s(n)`` for 0 <= n <= ``limit``.

    The table always covers at least 0 and 1. A negative limit raises ``ValueError``.
    """
    limit = max(non_negative_int(limit, "limit"), 1)
    table = array("Q", bytes(8 * (limit + 1)))
    for d in range(1, limit // 2 + 1):
        for multiple in range(2 * d, limit + 1, d):
            table[multiple] += d
    return table


def proper_divisor_sum_sieve(n: int, table: array) -> int:
    """Return s(n) from a table built by :func:`build_divisor_sum_sieve`.

    Raises ``ValueError`` if n is negative or beyond the table.
    """
    return table[within_table(n, table, "divisor-sum")]


def extend_divisor_sums(table: array, old_limit: int, new_limit: int) -> None:
    """Grow ``table`` in place from covering ``old_limit`` to ``new_limit``.

    Every d up to ``new_limit // 2`` is visited again to find its first
    multiple above ``old_limit``, so growing in k chunks adds roughly
    k * N / 4 loop iterations of overhead on top of the one-shot sieve.
    """
    if new_limit <= old_limit:
        return
    if len(table) != old_limit + 1:
        raise ValueError(f"table covers {len(table) - 1}, not old_limit={old_limit}")

    table.frombytes(bytes(8 * (new_limit - old_limit)))
    for d in range(1, new_limit // 2 + 1):
        start = max(2 * d, (old_limit // d + 1) * d)
        for multiple in range(start, new_limit + 1, d):
            table[multiple] += d


def ensure_limit(
    table: array,
    current_limit: int,
    needed: int,
    growth_chunk: int,
    max_limit: Optional[int] = None,
    on_extend: Optional[Callable[[array], None]] = None,
    log: Logger = None,
) -> int:
    """Grow the table until it covers ``needed``, never past ``max_limit``.

    Grows by at least ``growth_chunk`` at a time. ``on_extend`` is called after
    each extension (the hunt uses it to save a checkpoint). Returns the new limit.
    """
    if growth_chunk < 1:
        raise ValueError("growth_chunk must be positive")
    if max_limit is not None:
        needed = min(needed, max_limit)

    while current_limit < needed:
        new_limit = max(current_limit + growth_chunk, needed)
        if max_limit is not None:
            new_limit = min(new_limit, max_limit)

        if log:
            log(f"Extending divisor table: {current_limit:,} -> {new_limit:,}")
        start = time.perf_counter()
        extend_divisor_sums(table, current_limit, new_limit)
        if log:
            log(f"Extension complete in {time.perf_counter() - start:.2f}s")

        current_limit = new_limit
        if on_extend is not None:
            on_extend(table)

    return current_limit
