"""Per-integer aliquot sums, s(n) = sum of the proper divisors of n.

Every function here answers the same question, with the same convention
(s(0) = s(1) = 0) and the same domain (non-negative integers; negative
values raise ``ValueError`` and non-integers ``TypeError``), so the
implementations can be swapped and compared:

* :func:`proper_divisor_sum_naive`  - check every candidate below n, O(n).
* :func:`proper_divisor_sum_sqrt`   - check candidates up to sqrt(n), O(sqrt n).
* :func:`proper_divisor_sum_cached` - the sqrt search plus a memo of divisor sets.

For many consecutive integers, the table-based methods in :mod:`aliquot.sieve`
and :mod:`aliquot.factorization` are much faster.
"""

from math import isqrt

from ._validation import non_negative_int


def proper_divisor_sum_naive(n: int) -> int:
    """Return s(n) by trying every d in 1..n-1. The O(n) baseline."""
    n = non_negative_int(n)
    if n <= 1:
        return 0
    total = 0
    for d in range(1, n):
        if n % d == 0:
            total += d
    return total


def proper_divisor_sum_sqrt(n: int) -> int:
    """Return s(n) by trial division up to sqrt(n), adding each divisor pair."""
    n = non_negative_int(n)
    if n <= 1:
        return 0
    total = 1
    for d in range(2, isqrt(n) + 1):
        if n % d == 0:
            pair = n // d
            total += d if pair == d else d + pair
    return total


def proper_divisor_sum_cached(n: int, cache: dict[int, frozenset[int]]) -> int:
    """Return s(n), memoising each number's set of proper divisors in ``cache``.

    This is the notebook's cached approach: when a divisor ``d`` of ``n`` is
    already cached, its divisors are merged in (a divisor of a divisor of n
    divides n). It still runs the full sqrt loop, so the cache only helps
    when the same n is asked for again; across a range it mostly costs memory.
    """
    return sum(_proper_divisor_set(non_negative_int(n), cache))


def _proper_divisor_set(n: int, cache: dict[int, frozenset[int]]) -> frozenset[int]:
    cached = cache.get(n)
    if cached is not None:
        return cached

    if n <= 1:
        result: frozenset[int] = frozenset()
    else:
        divisors = {1}
        for d in range(2, isqrt(n) + 1):
            if n % d == 0:
                pair = n // d
                divisors.add(d)
                divisors.add(pair)
                if d in cache:
                    divisors.update(cache[d])
                if pair in cache:
                    divisors.update(cache[pair])
        divisors.discard(n)
        result = frozenset(divisors)

    cache[n] = result
    return result


def proper_divisors(n: int) -> list[int]:
    """Return the proper divisors of ``n`` in increasing order ([] for n <= 1).

    >>> proper_divisors(28)
    [1, 2, 4, 7, 14]
    """
    n = non_negative_int(n)
    if n <= 1:
        return []
    small = [1]
    large = []
    for d in range(2, isqrt(n) + 1):
        if n % d == 0:
            small.append(d)
            if n // d != d:
                large.append(n // d)
    return small + large[::-1]
