"""Smallest-prime-factor (SPF) table and aliquot sums by factorisation.

With ``spf[n]`` = smallest prime factor of n, any n in the table factors in
O(log n) divisions, and

    sigma(n) = product over p^k || n of (1 + p + p^2 + ... + p^k)

gives the sum of all divisors; the aliquot sum is s(n) = sigma(n) - n.

Building the table is a sieve of Eratosthenes variant, about O(N log log N).
The table is an ``array('I')`` (4 bytes per entry), which limits it to
n < 2**32.
"""

from array import array
from math import isqrt

SPF_MAX = 2**32 - 1


def build_spf_table(limit: int) -> array:
    """Return ``spf`` with ``spf[n]`` = smallest prime factor of n, for 0 <= n <= ``limit``.

    ``spf[0] = 0`` and ``spf[1] = 1`` by convention.
    """
    limit = max(limit, 1)
    if limit > SPF_MAX:
        raise ValueError(f"SPF table is limited to n <= {SPF_MAX:,}")

    spf = array("I", range(limit + 1))
    for p in range(2, isqrt(limit) + 1):
        if spf[p] == p:  # p is prime
            for multiple in range(p * p, limit + 1, p):
                if spf[multiple] == multiple:
                    spf[multiple] = p
    return spf


def factorize(n: int, spf: array) -> dict[int, int]:
    """Return the prime factorisation of ``n`` as ``{prime: exponent}``."""
    factors: dict[int, int] = {}
    while n > 1:
        p = spf[n]
        while n % p == 0:
            n //= p
            factors[p] = factors.get(p, 0) + 1
    return factors


def divisor_sum_spf(n: int, spf: array) -> int:
    """Return sigma(n), the sum of *all* positive divisors of n (sigma(1) = 1)."""
    result = 1
    while n > 1:
        p = spf[n]
        power = 1
        term = 1
        while n % p == 0:
            n //= p
            power *= p
            term += power
        result *= term
    return result


def proper_divisor_sum_spf(n: int, spf: array) -> int:
    """Return s(n) = sigma(n) - n using an SPF table that covers n."""
    if n <= 1:
        return 0
    return divisor_sum_spf(n, spf) - n
