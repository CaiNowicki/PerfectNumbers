"""Command-line interface: ``python -m aliquot <command>``.

Commands:

    perfect    list perfect numbers up to a limit
    sequence   follow one aliquot sequence and classify it
    cycles     find perfect numbers, amicable pairs and sociable cycles
    benchmark  compare the divisor-sum algorithms
    hunt       advanced: long, resumable cycle search with checkpoints
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Optional, Sequence

from .checkpoint import CheckpointError
from .cycles import Outcome, cycle_kind, find_cycles, hunt_sociable_cycles, perfect_numbers_up_to, trace_sequence
from .divisors import proper_divisor_sum_sqrt
from .factorization import build_spf_table, proper_divisor_sum_spf
from .sieve import build_divisor_sum_sieve

ARROW = " → "


def _positive_int(text: str) -> int:
    value = int(text.replace("_", "").replace(",", ""))
    if value < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return value


def _non_negative_int(text: str) -> int:
    value = int(text.replace("_", "").replace(",", ""))
    if value < 0:
        raise argparse.ArgumentTypeError("must be zero or positive")
    return value


def cmd_perfect(args) -> int:
    if args.method == "sieve":
        perfect = perfect_numbers_up_to(args.limit)
    else:
        spf = build_spf_table(args.limit)
        perfect = [n for n in range(2, args.limit + 1) if proper_divisor_sum_spf(n, spf) == n]

    print(f"Perfect numbers up to {args.limit:,}: {', '.join(f'{n:,}' for n in perfect) or 'none'}")
    odd = [n for n in perfect if n % 2]
    if not odd:
        print(
            f"No odd perfect numbers up to {args.limit:,}. "
            "This is a bounded check, not a proof that none exist."
        )
    return 0


def format_sequence(result) -> str:
    terms = [f"{n:,}" for n in result.sequence]
    if result.outcome is Outcome.CYCLE:
        terms.append(f"{result.cycle_entry:,}")
    elif result.outcome is Outcome.MAX_STEPS:
        terms.append("...")
    elif result.outcome is Outcome.OUT_OF_RANGE:
        terms.append(f"{result.out_of_range_value:,} (out of range)")
    if len(terms) > 40:
        terms = terms[:20] + [f"... ({len(terms) - 30} terms) ..."] + terms[-10:]
    return ARROW.join(terms)


def cmd_sequence(args) -> int:
    result = trace_sequence(
        args.start, proper_divisor_sum_sqrt, max_steps=args.max_steps, max_value=args.max_value
    )
    print(f"Starting value: {args.start:,}")
    print(f"Sequence: {format_sequence(result)}")
    if result.outcome is Outcome.CYCLE:
        print(f"Cycle length: {len(result.cycle)}")
        if args.start not in result.cycle:
            print(f"Steps before entering the cycle: {result.sequence.index(result.cycle_entry)}")
    elif result.outcome is Outcome.TERMINATED:
        print(f"Steps to reach 0: {len(result.sequence) - 1}")
    print(f"Classification: {result.classification()}")
    return 0 if result.resolved else 2


def cmd_cycles(args) -> int:
    table_limit = args.table_limit or args.limit * 10
    if table_limit < args.limit:
        print("--table-limit must be at least --limit", file=sys.stderr)
        return 1

    print(f"Building divisor-sum table up to {table_limit:,}...", file=sys.stderr)
    table = build_divisor_sum_sieve(table_limit)
    search = find_cycles(args.limit, table, max_steps=args.max_steps, min_length=args.min_length)

    shown = [c for c in search.cycles if c[0] <= args.limit]
    print(f"Cycles with smallest member <= {args.limit:,} (length >= {args.min_length}):")
    for cycle in shown:
        members = ARROW.join(f"{n:,}" for n in cycle)
        print(f"  {cycle_kind(len(cycle)):<28} {members}")
    if not shown:
        print("  none")

    o = search.outcomes
    print(
        f"\nStarts 1..{args.limit:,}: {o[Outcome.TERMINATED]:,} terminated, "
        f"{o[Outcome.CYCLE]:,} reached a cycle, "
        f"{o[Outcome.OUT_OF_RANGE]:,} left the table (> {table_limit:,}), "
        f"{o[Outcome.MAX_STEPS]:,} hit the {args.max_steps:,}-step cap."
    )
    if search.unresolved:
        examples = ", ".join(f"{n:,}" for n in search.unresolved_examples)
        print(
            f"Unresolved starts (e.g. {examples}) have unknown fate within these bounds; "
            "a cycle with a member above the table limit would not be listed."
        )
    return 0


def cmd_benchmark(args) -> int:
    from .benchmark import (
        METHODS,
        METHODS_BY_NAME,
        as_dicts,
        environment,
        format_header,
        run_benchmarks,
    )

    sizes = []
    size = 100
    while size < args.limit:
        sizes.append(size)
        size *= 10
    sizes.append(args.limit)

    methods = [METHODS_BY_NAME[m] for m in args.methods] if args.methods else METHODS
    print(format_header())
    results = run_benchmarks(
        sizes, methods, budget_seconds=args.budget, measure_memory=not args.no_memory
    )
    if all(r.matches_reference for r in results):
        print("\nAll methods produced identical results at every size.")
    else:
        print("\nWARNING: some methods disagreed with the reference.")

    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        with open(args.output, "w") as f:
            json.dump({"environment": environment(), "results": as_dicts(results)}, f, indent=2)
        print(f"Saved {args.output}")
    return 0 if all(r.matches_reference for r in results) else 1


def cmd_hunt(args) -> int:
    try:
        state = hunt_sociable_cycles(
            max_limit=args.max_limit,
            start_at=args.start_at,
            scan_block_size=args.block_size,
            growth_chunk=args.growth_chunk,
            max_steps=args.max_steps,
            checkpoint_dir=args.checkpoint_dir,
        )
    except CheckpointError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    longest = state["longest_cycle"]
    print(f"\nKnown cycles of length >= 2: {len(state['known_cycles']):,}")
    if longest:
        print(f"Longest: {cycle_kind(len(longest))}, smallest member {longest[0]:,}")
    print(f"Checkpoint: {args.checkpoint_dir}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m aliquot",
        description="Explore perfect numbers, amicable pairs and sociable aliquot cycles.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("perfect", help="list perfect numbers up to a limit")
    p.add_argument("--limit", type=_positive_int, required=True)
    p.add_argument("--method", choices=["sieve", "spf"], default="sieve")
    p.set_defaults(func=cmd_perfect)

    p = sub.add_parser("sequence", help="follow and classify one aliquot sequence")
    p.add_argument("--start", type=_non_negative_int, required=True)
    p.add_argument("--max-steps", type=_positive_int, default=1_000)
    p.add_argument(
        "--max-value",
        type=_positive_int,
        default=10**10,
        help="largest value to evaluate; s(n) uses trial division, so each step costs O(sqrt n)",
    )
    p.set_defaults(func=cmd_sequence)

    p = sub.add_parser("cycles", help="find cycles reached from starts 1..limit")
    p.add_argument("--limit", type=_positive_int, required=True)
    p.add_argument("--table-limit", type=_positive_int, help="divisor table size (default 10 x limit)")
    p.add_argument("--max-steps", type=_positive_int, default=10_000)
    p.add_argument("--min-length", type=_positive_int, default=1, help="1 includes perfect numbers")
    p.set_defaults(func=cmd_cycles)

    p = sub.add_parser("benchmark", help="compare divisor-sum algorithms on 100, 1000, ... up to limit")
    p.add_argument("--limit", type=_positive_int, default=10_000)
    p.add_argument("--budget", type=float, default=60.0, help="skip a method projected to take longer (s)")
    p.add_argument("--methods", nargs="+", choices=["naive", "sqrt", "cached", "sieve", "spf"])
    p.add_argument("--no-memory", action="store_true", help="skip the tracemalloc runs")
    p.add_argument("--output", help="write results as JSON")
    p.set_defaults(func=cmd_benchmark)

    p = sub.add_parser("hunt", help="advanced: resumable block-by-block cycle hunt with checkpoints")
    p.add_argument("--max-limit", type=_positive_int, required=True)
    p.add_argument("--start-at", type=_positive_int, default=2)
    p.add_argument("--block-size", type=_positive_int, default=1_000_000)
    p.add_argument("--growth-chunk", type=_positive_int, default=50_000_000)
    p.add_argument("--max-steps", type=_positive_int, default=10_000)
    p.add_argument("--checkpoint-dir", default="results/checkpoints")
    p.set_defaults(func=cmd_hunt)

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)
