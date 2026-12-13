import pytest

from aliquot.cli import main


def run(capsys, *argv):
    code = main(list(argv))
    return code, capsys.readouterr().out


def test_sequence_amicable(capsys):
    code, out = run(capsys, "sequence", "--start", "220")
    assert code == 0
    assert out.splitlines() == [
        "Starting value: 220",
        "Sequence: 220 → 284 → 220",
        "Cycle length: 2",
        "Classification: Amicable pair",
    ]


@pytest.mark.parametrize(
    "argv, code, expected",
    [
        (["--start", "7"], 0, "Classification: Terminates at 0"),
        (["--start", "28"], 0, "Classification: Perfect number"),
        (["--start", "12496"], 0, "Classification: Sociable cycle of length 5"),
        (["--start", "276", "--max-steps", "5"], 2, "Undetermined: no repeat or 0 within 5 steps"),
        (["--start", "276", "--max-value", "10000"], 2, "above the supported maximum 10,000"),
    ],
)
def test_sequence_outcomes(capsys, argv, code, expected):
    got_code, out = run(capsys, "sequence", *argv)
    assert got_code == code
    assert expected in out


def test_perfect(capsys):
    code, out = run(capsys, "perfect", "--limit", "10000")
    assert code == 0
    assert "6, 28, 496, 8,128" in out
    assert "not a proof" in out


def test_cycles(capsys):
    code, out = run(capsys, "cycles", "--limit", "13000", "--table-limit", "20000")
    assert code == 0
    assert "220 → 284" in out
    assert "Sociable cycle of length 5" in out
    assert "left the table" in out


def test_benchmark_small(capsys):
    code, out = run(capsys, "benchmark", "--limit", "1000", "--no-memory")
    assert code == 0
    assert "Reference check passed" in out
    assert "agreed with each other" in out


def test_hunt(capsys, tmp_path):
    code, out = run(
        capsys, "hunt", "--max-limit", "5000", "--block-size", "1000",
        "--growth-chunk", "2000", "--checkpoint-dir", str(tmp_path),
    )
    assert code == 0
    assert (tmp_path / "hunt_state.json").exists()
    assert "Amicable pair" in out


def test_hunt_reports_incompatible_resume(capsys, tmp_path):
    base = ["hunt", "--max-limit", "3000", "--block-size", "1000", "--growth-chunk", "2000",
            "--checkpoint-dir", str(tmp_path)]
    assert main(base + ["--max-steps", "100"]) == 0
    capsys.readouterr()
    assert main(base + ["--max-steps", "200"]) == 1
    err = capsys.readouterr().err
    assert "cannot resume" in err and "max_steps" in err
