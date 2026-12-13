import pytest

from aliquot.cycles import (
    Outcome,
    find_cycles,
    follow_sequence,
    hunt_sociable_cycles,
    normalize_cycle,
    perfect_numbers_up_to,
    trace_sequence,
)
from aliquot.divisors import proper_divisor_sum_sqrt
from aliquot.sieve import build_divisor_sum_sieve

SOCIABLE_5 = (12496, 14288, 15472, 14536, 14264)
AMICABLE_BELOW_10K = [(220, 284), (1184, 1210), (2620, 2924), (5020, 5564), (6232, 6368)]


@pytest.fixture(scope="module")
def table():
    return build_divisor_sum_sieve(20_000)


@pytest.mark.parametrize(
    "start, outcome, cycle",
    [
        pytest.param(7, Outcome.TERMINATED, None, id="7-terminates"),
        pytest.param(6, Outcome.CYCLE, (6,), id="6-perfect"),
        pytest.param(28, Outcome.CYCLE, (28,), id="28-perfect"),
        pytest.param(220, Outcome.CYCLE, (220, 284), id="220-amicable"),
        pytest.param(284, Outcome.CYCLE, (220, 284), id="284-normalized"),
        pytest.param(12496, Outcome.CYCLE, SOCIABLE_5, id="12496-sociable-5"),
    ],
)
def test_known_cycles(table, start, outcome, cycle):
    result = follow_sequence(start, table)
    assert result.outcome is outcome
    assert result.cycle == cycle


@pytest.mark.parametrize("start", [7, 6, 28, 220, 284, 12496])
def test_table_and_trial_division_agree(table, start):
    a = follow_sequence(start, table)
    b = trace_sequence(start, proper_divisor_sum_sqrt)
    assert (a.outcome, a.cycle, a.sequence) == (b.outcome, b.cycle, b.sequence)


def test_terminating_sequence_ends_in_zero(table):
    result = follow_sequence(7, table)
    assert result.sequence == [7, 1, 0]
    assert result.resolved
    assert result.classification() == "Terminates at 0"


def test_sociable_cycle_order_follows_s(table):
    cycle = follow_sequence(14264, table).cycle
    assert cycle == SOCIABLE_5
    for a, b in zip(cycle, cycle[1:] + cycle[:1]):
        assert table[a] == b


def test_classifications(table):
    assert follow_sequence(6, table).classification() == "Perfect number"
    assert follow_sequence(284, table).classification() == "Amicable pair"
    assert follow_sequence(12496, table).classification() == "Sociable cycle of length 5"
    entering = follow_sequence(562, table)  # 562 -> 284 -> 220 -> 284
    assert entering.cycle == (220, 284)
    assert entering.cycle_entry == 284
    assert entering.classification().startswith("Enters amicable pair")


def test_out_of_range_is_not_a_failure_to_find_a_cycle():
    small = build_divisor_sum_sieve(250)
    result = follow_sequence(220, small)  # s(220) = 284 > 250
    assert result.outcome is Outcome.OUT_OF_RANGE
    assert result.out_of_range_value == 284
    assert result.cycle is None
    assert not result.resolved


def test_max_steps_is_reported(table):
    result = follow_sequence(12496, table, max_steps=3)
    assert result.outcome is Outcome.MAX_STEPS
    assert result.sequence == [12496, 14288, 15472]
    assert not result.resolved


def test_max_steps_exactly_enough_to_close_cycle(table):
    assert follow_sequence(12496, table, max_steps=5).outcome is Outcome.CYCLE


def test_start_zero_and_invalid_arguments(table):
    assert follow_sequence(0, table).outcome is Outcome.TERMINATED
    with pytest.raises(ValueError):
        trace_sequence(-1, proper_divisor_sum_sqrt)
    with pytest.raises(ValueError):
        trace_sequence(5, proper_divisor_sum_sqrt, max_steps=0)


def test_normalize_cycle():
    assert normalize_cycle([284, 220]) == (220, 284)
    assert normalize_cycle([14288, 15472, 14536, 14264, 12496]) == SOCIABLE_5
    assert normalize_cycle([6]) == (6,)


def test_perfect_numbers_up_to(table):
    assert perfect_numbers_up_to(10_000) == [6, 28, 496, 8128]
    assert perfect_numbers_up_to(20_000, table) == [6, 28, 496, 8128]
    with pytest.raises(ValueError):
        perfect_numbers_up_to(30_000, table)


def test_find_cycles(table):
    search = find_cycles(10_000, table, min_length=2)
    below = [c for c in search.cycles if c[0] <= 10_000]
    assert below == AMICABLE_BELOW_10K
    # Some starts below 10k run into the 12496 cycle.
    assert SOCIABLE_5 in search.cycles
    assert sum(search.outcomes.values()) == 10_000


def test_find_cycles_counts_unresolved_separately():
    search = find_cycles(1_000, build_divisor_sum_sieve(1_000))
    assert search.unresolved == search.outcomes[Outcome.OUT_OF_RANGE] > 0
    assert 138 in search.unresolved_examples  # 138 -> 150 -> 222 -> ... climbs past 1000
    assert (6,) in search.cycles and (220, 284) in search.cycles


@pytest.mark.slow
def test_28_cycle():
    result = follow_sequence(14316, build_divisor_sum_sieve(700_000))
    assert result.outcome is Outcome.CYCLE
    assert len(result.cycle) == 28
    assert result.cycle[0] == 14316
    assert max(result.cycle) == 629_072


def test_hunt_finds_known_cycles():
    state = hunt_sociable_cycles(max_limit=20_000, scan_block_size=4_000, growth_chunk=5_000, log=None)
    found = [tuple(c) for c in state["known_cycles"]]
    for pair in AMICABLE_BELOW_10K:
        assert pair in found
    assert SOCIABLE_5 in found
    assert tuple(state["longest_cycle"]) == SOCIABLE_5
    assert all(len(c) >= 2 for c in found)


def test_hunt_clamps_final_block_to_max_limit():
    # 10,007 is not a multiple of the block size, so the last block must be cut short.
    state = hunt_sociable_cycles(
        max_limit=10_007, scan_block_size=1_000, growth_chunk=3_000, log=None
    )
    assert state["next_start"] == 10_008
    assert sum(state["outcomes"].values()) == 10_007 - 1  # starts 2..10,007, each once


def test_hunt_rejects_bad_arguments():
    with pytest.raises(ValueError):
        hunt_sociable_cycles(max_limit=1, log=None)
    with pytest.raises(ValueError):
        hunt_sociable_cycles(max_limit=100, scan_block_size=0, log=None)


def test_cycle_functions_validate_limits(table):
    with pytest.raises(ValueError):
        perfect_numbers_up_to(-1)
    with pytest.raises(ValueError):
        find_cycles(-1)
    with pytest.raises(TypeError):
        trace_sequence(2.5, proper_divisor_sum_sqrt)


def test_start_beyond_table_is_out_of_range(table):
    result = follow_sequence(25_000, table)
    assert result.outcome is Outcome.OUT_OF_RANGE
    assert result.out_of_range_value == 25_000
