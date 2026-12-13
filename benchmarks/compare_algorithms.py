"""Full benchmark: every divisor-sum method on N = 100 ... 1,000,000.

    python benchmarks/compare_algorithms.py            # full run, a few minutes
    python benchmarks/compare_algorithms.py --quick    # up to 10,000

Writes to results/:

    benchmark_results.json    raw measurements and machine details
    benchmark_results.md      tables used in the README
    benchmark_time.png        total time vs N (log-log)
    benchmark_memory.png      peak traced memory vs N (log-log)

Graphs need matplotlib; without it, the data files are still written.
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from aliquot.benchmark import (  # noqa: E402
    DEFAULT_SIZES,
    METHODS,
    as_dicts,
    environment,
    format_header,
    measure_extension_overhead,
    run_benchmarks,
    summarize,
)

LABELS = {
    "naive": "naive, O(n) each",
    "sqrt": "sqrt, O(√n) each",
    "cached": "cached sqrt + memo",
    "sieve": "divisor-sum sieve",
    "spf": "SPF factorisation",
}


def plot(results, out_dir: Path) -> list[Path]:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed; skipping graphs")
        return []

    written = []
    for key, ylabel, title, filename, scale in [
        ("total_seconds", "total time (s)", "Time to compute s(n) for n = 1..N", "benchmark_time.png", 1),
        ("peak_memory_bytes", "peak traced memory (MB)", "Peak memory for n = 1..N", "benchmark_memory.png", 1 / 2**20),
    ]:
        fig, ax = plt.subplots(figsize=(7, 4.5))
        for method in METHODS:
            rows = [r for r in results if r["method"] == method.name and r[key] is not None]
            if rows:
                ax.plot(
                    [r["size"] for r in rows],
                    [r[key] * scale for r in rows],
                    marker="o",
                    label=LABELS[method.name],
                )
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlabel("N (input range 1..N)")
        ax.set_ylabel(ylabel)
        ax.set_title(title)
        ax.grid(True, which="major", alpha=0.3)
        ax.legend()
        fig.tight_layout()
        path = out_dir / filename
        fig.savefig(path, dpi=120)
        plt.close(fig)
        written.append(path)
    return written


def _ref_cell(r) -> str:
    scope = "all values" if r["reference_values_checked"] >= r["size"] else f"{r['reference_values_checked']:,} sampled"
    return f"{'pass' if r['matches_reference'] else 'FAIL'} vs {r['reference']} ({scope})"


def _agree_cell(r) -> str:
    return {True: "yes", False: "NO", None: "n/a (only method)"}[r["agrees_with_other_methods"]]


def markdown(results, overhead, env, budget, summary) -> str:
    lines = [
        "| Method | N | Build (s) | Total (s) | Values/s | Peak memory | Runs | Reference check | Agrees with others |",
        "|---|--:|--:|--:|--:|--:|--:|---|:-:|",
    ]
    for r in results:
        mem = r["peak_memory_bytes"]
        lines.append(
            f"| {r['method']} | {r['size']:,} | {r['build_seconds']:.4f} | {r['total_seconds']:.4f} "
            f"| {r['values_per_second']:,.0f} | {mem / 2**20:.2f} MB | {r['repeats']} "
            f"| {_ref_cell(r)} | {_agree_cell(r)} |"
        )
    skipped = []
    measured = {(r["method"], r["size"]) for r in results}
    sizes = sorted({r["size"] for r in results})
    for m in METHODS:
        missing = [s for s in sizes if (m.name, s) not in measured]
        if missing:
            skipped.append(f"{m.name} from N = {missing[0]:,}")
    lines += [
        "",
        f"Skipped (projected over the {budget:.0f} s budget): {', '.join(skipped) or 'none'}.",
        "",
        "Sieve extension overhead, growing to N = "
        f"{overhead['size']:,} in k equal chunks:",
        "",
        "| Construction | Seconds | vs one-shot |",
        "|---|--:|--:|",
    ]
    for row in overhead["rows"]:
        lines.append(f"| {row['label']} | {row['seconds']:.3f} | {row['overhead']:.2f}x |")
    lines += ["", *summary, "", f"Machine: Python {env['python']} ({env['implementation']}) on {env['platform']}.",
    ]
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Benchmark the divisor-sum algorithms.")
    parser.add_argument("--quick", action="store_true", help="only N up to 10,000")
    parser.add_argument(
        "--budget",
        type=float,
        default=120.0,
        help="skip a method projected to exceed this many seconds (default 120: cached runs at N=1e6, naive is skipped from N=1e5)",
    )
    parser.add_argument("--out", type=Path, default=ROOT / "results")
    args = parser.parse_args(argv)

    sizes = [s for s in DEFAULT_SIZES if not args.quick or s <= 10_000]
    overhead_size = 100_000 if args.quick else 1_000_000
    args.out.mkdir(parents=True, exist_ok=True)

    print(format_header())
    measurements = run_benchmarks(sizes, budget_seconds=args.budget)
    summary, all_match = summarize(measurements, methods_selected=len(METHODS))
    results = as_dicts(measurements)
    print()
    for line in summary:
        print(line)

    print(f"\nSieve extension overhead at N = {overhead_size:,}:")
    rows = measure_extension_overhead(overhead_size)
    for row in rows:
        print(f"  {row['label']:<18}{row['seconds']:>9.3f}s  {row['overhead']:.2f}x")
    overhead = {"size": overhead_size, "rows": rows}

    env = environment()
    (args.out / "benchmark_results.json").write_text(
        json.dumps(
            {"environment": env, "budget_seconds": args.budget, "verified": all_match, "summary": summary,
             "results": results, "extension_overhead": overhead},
            indent=2,
        )
        + "\n"
    )
    (args.out / "benchmark_results.md").write_text(markdown(results, overhead, env, args.budget, summary))
    for path in plot(results, args.out):
        print(f"Wrote {path.relative_to(ROOT) if path.is_relative_to(ROOT) else path}")
    print(f"Wrote {args.out / 'benchmark_results.json'} and benchmark_results.md")
    return 0 if all_match else 1


if __name__ == "__main__":
    sys.exit(main())
