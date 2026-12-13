"""Aliquot sequences and cycle detection.

The aliquot sequence of n is n, s(n), s(s(n)), ... A sequence ends in one of
four ways, and these are kept distinct (see :class:`Outcome`):

* ``TERMINATED``   - it reached 0 (every prime p goes p -> 1 -> 0);
* ``CYCLE``        - a value repeated, so the sequence loops forever;
* ``MAX_STEPS``    - it was still going after ``max_steps`` terms;
* ``OUT_OF_RANGE`` - it reached a value above the largest n we can evaluate.

The last two mean "we don't know", not "no cycle". A bounded search can only
say what happens within its bounds.

Cycles are stored rotated so their smallest member comes first, which makes
the same cycle found from different starts compare equal.
"""

import time
from array import array
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Callable, Optional, Sequence, Union

from ._validation import non_negative_int
from .checkpoint import IncompatibleCheckpointError, load_checkpoint, save_checkpoint
from .sieve import build_divisor_sum_sieve, ensure_limit, new_divisor_table, table_limit

Cycle = tuple[int, ...]
Logger = Optional[Callable[[str], None]]


class Outcome(Enum):
    TERMINATED = "terminated"
    CYCLE = "cycle"
    MAX_STEPS = "max_steps"
    OUT_OF_RANGE = "out_of_range"


@dataclass
class SequenceResult:
    """What happened when an aliquot sequence was followed from ``start``.

    ``sequence`` holds the distinct values visited, in order. It ends with 0
    for ``TERMINATED``; for ``CYCLE`` the repeated value is not appended again.
    """

    start: int
    outcome: Outcome
    sequence: list[int]
    cycle: Optional[Cycle] = None
    out_of_range_value: Optional[int] = None
    max_value: Optional[int] = None

    @property
    def steps(self) -> int:
        return len(self.sequence)

    @property
    def cycle_entry(self) -> Optional[int]:
        """The first value of the sequence that lies on the cycle (the one that repeats)."""
        if self.cycle is None:
            return None
        members = set(self.cycle)
        return next(n for n in self.sequence if n in members)

    @property
    def resolved(self) -> bool:
        """True if the fate of the sequence is known (terminated or cycled)."""
        return self.outcome in (Outcome.TERMINATED, Outcome.CYCLE)

    def classification(self) -> str:
        if self.outcome is Outcome.TERMINATED:
            return "Terminates at 0"
        if self.outcome is Outcome.MAX_STEPS:
            return f"Undetermined: no repeat or 0 within {self.steps} steps"
        if self.outcome is Outcome.OUT_OF_RANGE:
            return (
                f"Undetermined: reached {self.out_of_range_value:,}, above the "
                f"supported maximum {self.max_value:,}"
            )
        kind = cycle_kind(len(self.cycle))
        if self.start in self.cycle:
            return kind
        return f"Enters {kind.lower()} {self.cycle}"


def cycle_kind(length: int) -> str:
    if length == 1:
        return "Perfect number"
    if length == 2:
        return "Amicable pair"
    return f"Sociable cycle of length {length}"


def normalize_cycle(cycle: Sequence[int]) -> Cycle:
    """Rotate ``cycle`` so its smallest member comes first."""
    cycle = list(cycle)
    i = cycle.index(min(cycle))
    return tuple(cycle[i:] + cycle[:i])


def trace_sequence(
    start: int,
    s: Callable[[int], int],
    max_steps: int = 10_000,
    max_value: Optional[int] = None,
) -> SequenceResult:
    """Follow the aliquot sequence from ``start`` using the function ``s``.

    ``max_value`` is the largest n that ``s`` can be asked about (for a table,
    its limit); ``max_steps`` caps the number of distinct terms visited.
    """
    start = non_negative_int(start, "start")
    if max_steps < 1:
        raise ValueError("max_steps must be at least 1")

    seen_at: dict[int, int] = {}
    sequence: list[int] = []
    n = start
    while True:
        if n == 0:
            sequence.append(0)
            return SequenceResult(start, Outcome.TERMINATED, sequence, max_value=max_value)
        if n in seen_at:
            cycle = normalize_cycle(sequence[seen_at[n]:])
            return SequenceResult(start, Outcome.CYCLE, sequence, cycle=cycle, max_value=max_value)
        if max_value is not None and n > max_value:
            return SequenceResult(
                start, Outcome.OUT_OF_RANGE, sequence, out_of_range_value=n, max_value=max_value
            )
        if len(sequence) >= max_steps:
            return SequenceResult(start, Outcome.MAX_STEPS, sequence, max_value=max_value)
        seen_at[n] = len(sequence)
        sequence.append(n)
        n = s(n)


def follow_sequence(start: int, table: array, max_steps: int = 10_000) -> SequenceResult:
    """:func:`trace_sequence` over a divisor-sum table; values above the table are out of range.

    A start beyond the table is reported as ``OUT_OF_RANGE``, like any other
    value the table cannot evaluate.
    """
    return trace_sequence(start, table.__getitem__, max_steps, max_value=table_limit(table))


def perfect_numbers_up_to(limit: int, table: Optional[array] = None) -> list[int]:
    """Return every perfect number n with 2 <= n <= ``limit``."""
    limit = non_negative_int(limit, "limit")
    if table is None:
        table = build_divisor_sum_sieve(limit)
    if table_limit(table) < limit:
        raise ValueError("table does not cover limit")
    return [n for n in range(2, limit + 1) if table[n] == n]


@dataclass
class CycleSearch:
    """Result of a bounded cycle search over starting values 1..limit."""

    limit: int
    table_limit: int
    max_steps: int
    cycles: list[Cycle]
    outcomes: dict[Outcome, int]
    unresolved_examples: list[int] = field(default_factory=list)

    @property
    def unresolved(self) -> int:
        return self.outcomes[Outcome.MAX_STEPS] + self.outcomes[Outcome.OUT_OF_RANGE]


def find_cycles(
    limit: int,
    table: Optional[array] = None,
    max_steps: int = 10_000,
    min_length: int = 1,
) -> CycleSearch:
    """Follow every start in 1..``limit`` and collect the cycles they reach.

    Any cycle whose smallest member is <= ``limit`` and whose members all fit
    in the table is guaranteed to be found, because each member is itself a
    start. Starts that leave the table or exceed ``max_steps`` are counted as
    unresolved, not as "no cycle".
    """
    limit = non_negative_int(limit, "limit")
    if table is None:
        table = build_divisor_sum_sieve(limit)
    if table_limit(table) < limit:
        raise ValueError("table does not cover limit")

    outcomes = {o: 0 for o in Outcome}
    found: set[Cycle] = set()
    unresolved_examples: list[int] = []
    for n in range(1, limit + 1):
        result = follow_sequence(n, table, max_steps)
        outcomes[result.outcome] += 1
        if result.cycle is not None and len(result.cycle) >= min_length:
            found.add(result.cycle)
        elif not result.resolved and len(unresolved_examples) < 10:
            unresolved_examples.append(n)

    return CycleSearch(
        limit=limit,
        table_limit=table_limit(table),
        max_steps=max_steps,
        cycles=sorted(found),
        outcomes=outcomes,
        unresolved_examples=unresolved_examples,
    )


def check_resume_compatible(state: dict, parameters: dict, max_limit: int) -> None:
    """Raise :class:`IncompatibleCheckpointError` if a saved hunt can't continue with these settings."""
    saved = state.get("parameters", {})
    problems = [
        f"{name}: checkpoint used {saved.get(name)!r}, this call uses {value!r}"
        for name, value in parameters.items()
        if saved.get(name) != value
    ]
    if max_limit < state["max_limit"]:
        problems.append(
            f"max_limit: checkpoint reached {state['max_limit']:,}; it can be raised but not lowered "
            f"(this call uses {max_limit:,})"
        )
    if problems:
        raise IncompatibleCheckpointError(
            "cannot resume: search parameters differ from the checkpoint, so the saved and new "
            "counts would mean different things. Use the original values or a new checkpoint "
            "directory.\n  " + "\n  ".join(problems)
        )


def hunt_sociable_cycles(
    max_limit: int,
    start_at: int = 2,
    scan_block_size: int = 1_000_000,
    growth_chunk: int = 50_000_000,
    max_steps: int = 10_000,
    checkpoint_dir: Optional[Union[str, Path]] = None,
    log: Logger = print,
) -> dict:
    """Advanced mode: scan starts ``start_at..max_limit`` block by block, with optional checkpoints.

    The divisor table grows only as the scan needs it, ``growth_chunk`` at a
    time, and never past ``max_limit``. The last block is clamped to
    ``max_limit``. Sequences that climb above the table at the time they are
    followed are counted as out of range.

    With ``checkpoint_dir`` set, a checkpoint is saved after every table
    extension and every block, and a later call with the same directory
    resumes from it (``start_at`` is then ignored).

    Resuming only makes sense with the same search semantics, so the
    parameters that decide how each start is classified (``max_steps``,
    ``scan_block_size`` and ``growth_chunk``, which together fix the
    table size each start is judged against) are saved and must match;
    otherwise :class:`~aliquot.checkpoint.IncompatibleCheckpointError` is
    raised rather than mixing counts from two different definitions of
    "unresolved". ``max_limit`` may be raised to continue the scan further,
    but never lowered. Raising it does **not** revisit earlier starts: a
    start recorded as out of range under the old, smaller table stays
    counted that way. ``state["limit_history"]`` records which starts were
    scanned under which ``max_limit``. To reclassify everything with a larger
    table, start a fresh hunt in a new directory.

    Returns the final state dict: ``next_start``, ``known_cycles`` (sorted,
    length >= 2), ``longest_cycle``, ``outcomes``, ``elapsed`` and more.
    """
    if max_limit < 2:
        raise ValueError("max_limit must be at least 2")
    if scan_block_size < 1:
        raise ValueError("scan_block_size must be positive")
    say = log or (lambda _msg: None)

    if growth_chunk < 1:
        raise ValueError("growth_chunk must be positive")
    if max_steps < 1:
        raise ValueError("max_steps must be at least 1")
    parameters = {
        "max_steps": max_steps,
        "scan_block_size": scan_block_size,
        "growth_chunk": growth_chunk,
    }

    table, state = (None, None)
    if checkpoint_dir is not None:
        table, state = load_checkpoint(checkpoint_dir)
    if state is not None:
        check_resume_compatible(state, parameters, max_limit)

    if table is None:
        table = new_divisor_table()
    else:
        if table_limit(table) > max_limit:
            # A table saved without state may be larger than this hunt allows.
            del table[max_limit + 1:]
        say(f"Loaded divisor table up to {table_limit(table):,}")
    current_limit = table_limit(table)

    if state is None:
        next_start = max(start_at, 2)
        known_cycles: set[Cycle] = set()
        outcomes = {o.value: 0 for o in Outcome}
        elapsed_before = 0.0
        limit_history: list[dict] = []
    else:
        next_start = state["next_start"]
        known_cycles = {tuple(c) for c in state["known_cycles"]}
        outcomes = dict(state["outcomes"])
        elapsed_before = state["elapsed"]
        limit_history = [dict(h) for h in state["limit_history"]]
        say(f"Resuming scan at {next_start:,}")

    if next_start <= max_limit and (not limit_history or limit_history[-1]["max_limit"] != max_limit):
        limit_history.append({"max_limit": max_limit, "first_start": next_start})

    run_start = time.perf_counter()

    def snapshot() -> dict:
        ordered = sorted(known_cycles)
        longest = max(ordered, key=len, default=())
        return {
            "next_start": next_start,
            "max_limit": max_limit,
            "parameters": parameters,
            "limit_history": limit_history,
            "known_cycles": [list(c) for c in ordered],
            "longest_cycle": list(longest),
            "outcomes": outcomes,
            "elapsed": elapsed_before + time.perf_counter() - run_start,
        }

    def checkpoint(*_ignored) -> None:
        if checkpoint_dir is not None:
            save_checkpoint(checkpoint_dir, table, snapshot())

    while next_start <= max_limit:
        block_end = min(next_start + scan_block_size - 1, max_limit)
        current_limit = ensure_limit(
            table,
            current_limit,
            needed=block_end,
            growth_chunk=growth_chunk,
            max_limit=max_limit,
            on_extend=checkpoint,
            log=log,
        )

        block_timer = time.perf_counter()
        for n in range(next_start, block_end + 1):
            result = follow_sequence(n, table, max_steps)
            outcomes[result.outcome.value] += 1
            cycle = result.cycle
            if cycle is None or len(cycle) < 2 or cycle in known_cycles:
                continue
            known_cycles.add(cycle)
            say(f"New cycle: {cycle_kind(len(cycle)).lower()}, smallest member {cycle[0]:,}")

        say(
            f"Scanned {next_start:,}..{block_end:,} in {time.perf_counter() - block_timer:.2f}s "
            f"({len(known_cycles):,} cycles known, "
            f"{outcomes['out_of_range'] + outcomes['max_steps']:,} starts unresolved)"
        )
        next_start = block_end + 1
        checkpoint()

    say(f"Reached max_limit {max_limit:,}.")
    return snapshot()
