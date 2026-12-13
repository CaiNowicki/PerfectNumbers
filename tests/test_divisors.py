"""Every divisor-sum algorithm must give the same s(n)."""

from array import array

import pytest

from aliquot.divisors import (
    proper_divisor_sum_cached,
    proper_divisor_sum_naive,
    proper_divisor_sum_sqrt,
    proper_divisors,
)
from aliquot.factorization import build_spf_table, divisor_sum_spf, factorize, proper_divisor_sum_spf
from aliquot.sieve import (
    build_divisor_sum_sieve,
    ensure_limit,
    extend_divisor_sums,
    new_divisor_table,
    proper_divisor_sum_sieve,
)

CROSS_CHECK_LIMIT = 1_000


def _make_algorithms(limit):
    """Return {name: s} where s(n) computes the proper divisor sum for 1 <= n <= limit."""
    cache: dict = {}
    sieve = build_divisor_sum_sieve(limit)
    spf = build_spf_table(limit)
    return {
        "naive": proper_divisor_sum_naive,
        "sqrt": proper_divisor_sum_sqrt,
        "cached": lambda n: proper_divisor_sum_cached(n, cache),
        "sieve": lambda n: proper_divisor_sum_sieve(n, sieve),
        "spf": lambda n: proper_divisor_sum_spf(n, spf),
    }


ALGORITHMS = _make_algorithms(CROSS_CHECK_LIMIT)


@pytest.fixture(params=sorted(ALGORITHMS))
def s(request):
    return ALGORITHMS[request.param]


@pytest.mark.parametrize(
    "n, expected",
    [
        pytest.param(1, 0, id="1-boundary"),
        pytest.param(2, 1, id="2-prime"),
        pytest.param(12, 16, id="12-abundant"),
        pytest.param(16, 15, id="16-perfect-square"),
        pytest.param(28, 28, id="28-perfect"),
        pytest.param(220, 284, id="220-amicable"),
        pytest.param(284, 220, id="284-amicable"),
    ],
)
def test_known_values(s, n, expected):
    assert s(n) == expected


def test_cross_validation_1_to_1000():
    reference = [proper_divisor_sum_naive(n) for n in range(1, CROSS_CHECK_LIMIT + 1)]
    for name, s in ALGORITHMS.items():
        got = [s(n) for n in range(1, CROSS_CHECK_LIMIT + 1)]
        mismatches = [(n, a, b) for n, a, b in zip(range(1, CROSS_CHECK_LIMIT + 1), got, reference) if a != b]
        assert not mismatches, f"{name} disagrees with naive at (n, got, expected): {mismatches[:5]}"


@pytest.mark.parametrize("fn", [proper_divisor_sum_naive, proper_divisor_sum_sqrt])
def test_zero_and_one(fn):
    assert fn(0) == 0
    assert fn(1) == 0


def test_cached_reuses_cache():
    cache = {}
    assert proper_divisor_sum_cached(28, cache) == 28
    assert cache[28] == frozenset({1, 2, 4, 7, 14})
    assert proper_divisor_sum_cached(28, cache) == 28


def test_proper_divisors_list():
    assert proper_divisors(1) == []
    assert proper_divisors(16) == [1, 2, 4, 8]
    assert proper_divisors(28) == [1, 2, 4, 7, 14]
    assert sum(proper_divisors(220)) == 284


def test_sieve_table_shape():
    table = build_divisor_sum_sieve(100)
    assert isinstance(table, array) and table.typecode == "Q"
    assert len(table) == 101
    assert table[0] == table[1] == 0


@pytest.mark.parametrize("steps", [(100,), (7, 100), (10, 11, 500, 1_000), (999, 1_000)])
def test_incremental_sieve_matches_one_shot(steps):
    table = new_divisor_table()
    old = 1
    for new in steps:
        extend_divisor_sums(table, old, new)
        old = new
    assert table == build_divisor_sum_sieve(old)


def test_extend_rejects_wrong_old_limit():
    with pytest.raises(ValueError):
        extend_divisor_sums(new_divisor_table(), 5, 10)


def test_ensure_limit_respects_max_limit():
    table = new_divisor_table()
    limit = ensure_limit(table, 1, needed=5_000, growth_chunk=1_000_000, max_limit=1_234)
    assert limit == 1_234
    assert table == build_divisor_sum_sieve(1_234)


def test_spf_entries_are_smallest_prime_factors():
    spf = build_spf_table(2_000)
    assert spf[0] == 0 and spf[1] == 1
    for n in range(2, 2_001):
        p = spf[n]
        assert n % p == 0
        assert all(n % q for q in range(2, p)), f"{p} is not the smallest factor of {n}"


def test_factorize_and_sigma():
    spf = build_spf_table(1_000)
    assert factorize(1, spf) == {}
    assert factorize(360, spf) == {2: 3, 3: 2, 5: 1}
    assert factorize(997, spf) == {997: 1}
    assert divisor_sum_spf(28, spf) == 56
    assert divisor_sum_spf(1, spf) == 1


# --- Domain: non-negative integers only -----------------------------------

SMALL_SIEVE = build_divisor_sum_sieve(100)
SMALL_SPF = build_spf_table(100)

ALL_S = {
    "naive": proper_divisor_sum_naive,
    "sqrt": proper_divisor_sum_sqrt,
    "cached": lambda n: proper_divisor_sum_cached(n, {}),
    "sieve": lambda n: proper_divisor_sum_sieve(n, SMALL_SIEVE),
    "spf": lambda n: proper_divisor_sum_spf(n, SMALL_SPF),
    "proper_divisors": proper_divisors,
}


@pytest.mark.parametrize("name", sorted(ALL_S))
@pytest.mark.parametrize("n", [-1, -28])
def test_negative_input_raises_value_error(name, n):
    with pytest.raises(ValueError, match="non-negative"):
        ALL_S[name](n)


@pytest.mark.parametrize("name", sorted(ALL_S))
@pytest.mark.parametrize("n", [2.0, "12", None, True])
def test_non_integer_input_raises_type_error(name, n):
    with pytest.raises(TypeError, match="integer"):
        ALL_S[name](n)


@pytest.mark.parametrize("name", sorted(ALL_S))
def test_zero_is_in_the_domain(name):
    assert ALL_S[name](0) in (0, [])


@pytest.mark.parametrize(
    "call",
    [
        pytest.param(lambda: proper_divisor_sum_sieve(101, SMALL_SIEVE), id="sieve"),
        pytest.param(lambda: proper_divisor_sum_spf(101, SMALL_SPF), id="spf"),
        pytest.param(lambda: divisor_sum_spf(10_000, SMALL_SPF), id="sigma"),
        pytest.param(lambda: factorize(101, SMALL_SPF), id="factorize"),
    ],
)
def test_undersized_table_raises_value_error_not_index_error(call):
    with pytest.raises(ValueError, match="covers 0..100"):
        call()


def test_largest_covered_value_still_works():
    assert proper_divisor_sum_sieve(100, SMALL_SIEVE) == 117
    assert proper_divisor_sum_spf(100, SMALL_SPF) == 117


@pytest.mark.parametrize("build", [build_divisor_sum_sieve, build_spf_table])
def test_negative_table_limit_raises(build):
    with pytest.raises(ValueError, match="limit"):
        build(-5)


@pytest.mark.parametrize("build", [build_divisor_sum_sieve, build_spf_table])
def test_zero_limit_builds_minimal_table(build):
    assert len(build(0)) == 2


def test_sigma_and_factorize_reject_zero():
    with pytest.raises(ValueError):
        divisor_sum_spf(0, SMALL_SPF)
    with pytest.raises(ValueError):
        factorize(0, SMALL_SPF)
