"""Tools for exploring perfect numbers, amicable pairs and sociable cycles."""

from .checkpoint import CheckpointError, IncompatibleCheckpointError, load_checkpoint, save_checkpoint
from .cycles import (
    CycleSearch,
    Outcome,
    SequenceResult,
    cycle_kind,
    find_cycles,
    follow_sequence,
    hunt_sociable_cycles,
    normalize_cycle,
    perfect_numbers_up_to,
    trace_sequence,
)
from .divisors import (
    proper_divisor_sum_cached,
    proper_divisor_sum_naive,
    proper_divisor_sum_sqrt,
    proper_divisors,
)
from .factorization import build_spf_table, factorize, proper_divisor_sum_spf
from .sieve import build_divisor_sum_sieve, extend_divisor_sums, proper_divisor_sum_sieve

__all__ = [
    "CheckpointError",
    "CycleSearch",
    "IncompatibleCheckpointError",
    "Outcome",
    "SequenceResult",
    "build_divisor_sum_sieve",
    "build_spf_table",
    "cycle_kind",
    "extend_divisor_sums",
    "factorize",
    "find_cycles",
    "follow_sequence",
    "hunt_sociable_cycles",
    "load_checkpoint",
    "normalize_cycle",
    "perfect_numbers_up_to",
    "proper_divisor_sum_cached",
    "proper_divisor_sum_naive",
    "proper_divisor_sum_sieve",
    "proper_divisor_sum_spf",
    "proper_divisor_sum_sqrt",
    "proper_divisors",
    "save_checkpoint",
    "trace_sequence",
]

__version__ = "0.2.0"
