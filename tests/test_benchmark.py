"""The benchmark must not claim more verification than it performed."""

from aliquot.benchmark import METHODS_BY_NAME, Method, check_against_reference, run_benchmarks, summarize
from aliquot.cli import main

QUIET = dict(measure_memory=False, log=None)
# Correct everywhere except n = 96, where it is off by one.
OFF_BY_ONE = Method(
    "broken",
    lambda N: None,
    lambda n, _: METHODS_BY_NAME["sqrt"].query(n, None) + (n == 96),
    "deliberately wrong at one value",
)


def test_single_method_reports_no_cross_comparison(capsys):
    assert main(["benchmark", "--limit", "1000", "--methods", "spf", "--no-memory"]) == 0
    out = capsys.readouterr().out
    assert "Cross-algorithm comparison was not performed because only one method was selected." in out
    assert "agreed" not in out


def test_single_method_rows_have_no_agreement_value():
    results = run_benchmarks([100, 1_000], [METHODS_BY_NAME["spf"]], **QUIET)
    assert all(r.agrees_with_other_methods is None for r in results)
    assert all(r.matches_reference and r.reference == "sqrt" for r in results)


def test_sqrt_is_checked_against_naive_not_itself():
    results = run_benchmarks([100], [METHODS_BY_NAME["sqrt"]], **QUIET)
    assert results[0].reference == "naive"


def test_wrong_method_fails_reference_check_even_when_alone():
    results = run_benchmarks([100, 1_000], [OFF_BY_ONE], **QUIET)
    assert all(not r.matches_reference for r in results)
    lines, ok = summarize(results, methods_selected=1)
    assert not ok
    assert any("FAILED" in line for line in lines)


def test_disagreement_between_methods_is_reported():
    results = run_benchmarks([100], [METHODS_BY_NAME["sieve"], OFF_BY_ONE], **QUIET)
    assert all(r.agrees_with_other_methods is False for r in results)
    lines, ok = summarize(results)
    assert not ok
    assert any("DISAGREED" in line for line in lines)


def test_sizes_where_only_one_method_ran_are_not_counted_as_agreement():
    # As when a slow method is skipped at larger sizes: two methods at N=100, one at N=3000.
    both = run_benchmarks([100], [METHODS_BY_NAME["naive"], METHODS_BY_NAME["spf"]], **QUIET)
    alone = run_benchmarks([3_000], [METHODS_BY_NAME["spf"]], **QUIET)
    assert all(r.agrees_with_other_methods is True for r in both)
    assert alone[0].agrees_with_other_methods is None
    lines, ok = summarize(both + alone)
    assert ok
    assert any("agreed with each other at N=100;" in line and "only one method ran" in line for line in lines)


def test_large_sizes_are_sampled_with_a_fixed_seed():
    from array import array
    from aliquot.sieve import build_divisor_sum_sieve

    size = 200_000
    table = build_divisor_sum_sieve(size)
    out = array("Q", table)
    first = check_against_reference(METHODS_BY_NAME["sieve"], out, size, {})
    second = check_against_reference(METHODS_BY_NAME["sieve"], out, size, {})
    assert first == second == ("sqrt", first[1], True)
    assert 1_000 <= first[1] <= 1_002  # sample plus the endpoints
