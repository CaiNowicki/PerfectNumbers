import json
import os
import sys
from array import array

import pytest

import aliquot.checkpoint as checkpoint
from aliquot.checkpoint import (
    CheckpointError,
    IncompatibleCheckpointError,
    checkpoint_paths,
    load_checkpoint,
    load_divisor_table,
    load_state,
    save_checkpoint,
    save_divisor_table,
    save_state,
)
from aliquot.cycles import hunt_sociable_cycles
from aliquot.sieve import build_divisor_sum_sieve

HUNT = dict(scan_block_size=2_500, growth_chunk=5_000, log=None)


def test_table_round_trip(tmp_path):
    table = build_divisor_sum_sieve(5_000)
    path = tmp_path / "nested" / "table.bin"
    save_divisor_table(table, path)
    assert load_divisor_table(path) == table
    assert not (tmp_path / "nested" / "table.bin.tmp").exists()


def test_table_handles_full_64_bit_values(tmp_path):
    table = array("Q", [0, 2**63, 2**64 - 1])
    save_divisor_table(table, tmp_path / "t.bin")
    assert load_divisor_table(tmp_path / "t.bin") == table


def test_table_written_on_other_byte_order_is_swapped(tmp_path):
    table = array("Q", [0, 1, 284])
    swapped = array("Q", table)
    swapped.byteswap()
    save_divisor_table(swapped, tmp_path / "t.bin")
    other = "big" if sys.byteorder == "little" else "little"
    assert load_divisor_table(tmp_path / "t.bin", byteorder=other) == table


def test_state_round_trip(tmp_path):
    state = {"next_start": 42, "known_cycles": [[220, 284]]}
    save_state(state, tmp_path / "s.json")
    assert load_state(tmp_path / "s.json") == state


def test_missing_files_return_none(tmp_path):
    assert load_divisor_table(tmp_path / "nope.bin") is None
    assert load_state(tmp_path / "nope.json") is None
    assert load_checkpoint(tmp_path) == (None, None)


def test_checkpoint_round_trip_records_table_size(tmp_path):
    table = build_divisor_sum_sieve(1_000)
    save_checkpoint(tmp_path, table, {"next_start": 500})
    loaded_table, state = load_checkpoint(tmp_path)
    assert loaded_table == table
    assert state["next_start"] == 500
    assert state["table_entries"] == 1_001


def test_state_without_table_is_rejected(tmp_path):
    save_checkpoint(tmp_path, build_divisor_sum_sieve(100), {"next_start": 50})
    table_path, _ = checkpoint_paths(tmp_path)
    table_path.unlink()
    with pytest.raises(CheckpointError, match="missing"):
        load_checkpoint(tmp_path)


def test_table_shorter_than_state_is_rejected(tmp_path):
    save_checkpoint(tmp_path, build_divisor_sum_sieve(1_000), {"next_start": 50})
    table_path, _ = checkpoint_paths(tmp_path)
    save_divisor_table(build_divisor_sum_sieve(500), table_path)
    with pytest.raises(CheckpointError, match="entries"):
        load_checkpoint(tmp_path)


def test_truncated_table_file_is_rejected(tmp_path):
    save_checkpoint(tmp_path, build_divisor_sum_sieve(100), {"next_start": 50})
    table_path, _ = checkpoint_paths(tmp_path)
    with open(table_path, "r+b") as f:
        f.truncate(table_path.stat().st_size - 3)
    with pytest.raises(CheckpointError, match="whole number"):
        load_checkpoint(tmp_path)


def test_unknown_format_version_is_rejected(tmp_path):
    save_checkpoint(tmp_path, build_divisor_sum_sieve(100), {"next_start": 50})
    _, state_path = checkpoint_paths(tmp_path)
    state = json.loads(state_path.read_text())
    state["format_version"] = 999
    state_path.write_text(json.dumps(state))
    with pytest.raises(CheckpointError, match="format"):
        load_checkpoint(tmp_path)


def test_hunt_resumes_from_checkpoint(tmp_path):
    first = hunt_sociable_cycles(max_limit=10_000, checkpoint_dir=tmp_path, **HUNT)
    assert first["next_start"] == 10_001

    second = hunt_sociable_cycles(max_limit=20_000, checkpoint_dir=tmp_path, **HUNT)
    uninterrupted = hunt_sociable_cycles(max_limit=20_000, **HUNT)

    assert second["next_start"] == 20_001
    assert second["known_cycles"] == uninterrupted["known_cycles"]
    assert second["outcomes"] == uninterrupted["outcomes"]
    assert second["elapsed"] >= first["elapsed"]
    table, _ = load_checkpoint(tmp_path)
    assert table == build_divisor_sum_sieve(20_000)


def test_interrupted_save_leaves_a_consistent_resumable_checkpoint(tmp_path, monkeypatch):
    hunt_sociable_cycles(max_limit=10_000, checkpoint_dir=tmp_path, **HUNT)
    _, state_path = checkpoint_paths(tmp_path)
    before = load_state(state_path)

    # Crash the next save between committing the table and committing the state.
    real_replace = os.replace

    def crash_on_state(src, dst):
        if str(dst) == str(state_path):
            raise KeyboardInterrupt("simulated crash")
        real_replace(src, dst)

    monkeypatch.setattr(checkpoint.os, "replace", crash_on_state)
    with pytest.raises(KeyboardInterrupt):
        hunt_sociable_cycles(max_limit=20_000, checkpoint_dir=tmp_path, **HUNT)
    monkeypatch.setattr(checkpoint.os, "replace", real_replace)

    # The table on disk grew but the state is the old one: still a valid pair.
    table, state = load_checkpoint(tmp_path)
    assert state["next_start"] == before["next_start"]
    assert len(table) > state["table_entries"]

    resumed = hunt_sociable_cycles(max_limit=20_000, checkpoint_dir=tmp_path, **HUNT)
    uninterrupted = hunt_sociable_cycles(max_limit=20_000, **HUNT)
    assert resumed["known_cycles"] == uninterrupted["known_cycles"]
    assert resumed["outcomes"] == uninterrupted["outcomes"]


@pytest.mark.parametrize(
    "change",
    [
        pytest.param({"max_steps": 10_000}, id="max_steps"),
        pytest.param({"scan_block_size": 1_000}, id="scan_block_size"),
        pytest.param({"growth_chunk": 7_000}, id="growth_chunk"),
        pytest.param({"max_limit": 5_000}, id="lower-max_limit"),
    ],
)
def test_resume_with_incompatible_parameters_raises(tmp_path, change):
    original = dict(HUNT, max_steps=100, max_limit=10_000)
    hunt_sociable_cycles(checkpoint_dir=tmp_path, **original)
    _, state_path = checkpoint_paths(tmp_path)
    saved = state_path.read_bytes()

    name = next(iter(change))
    with pytest.raises(IncompatibleCheckpointError, match=name):
        hunt_sociable_cycles(checkpoint_dir=tmp_path, **{**original, **change, "max_limit": change.get("max_limit", 20_000)})

    # The failed resume must not touch the checkpoint.
    assert state_path.read_bytes() == saved


def test_incompatible_error_is_a_checkpoint_error():
    assert issubclass(IncompatibleCheckpointError, CheckpointError)


def test_raising_max_limit_continues_without_revisiting_earlier_starts(tmp_path):
    first = hunt_sociable_cycles(max_limit=10_000, checkpoint_dir=tmp_path, **HUNT)
    second = hunt_sociable_cycles(max_limit=20_000, checkpoint_dir=tmp_path, **HUNT)

    assert second["limit_history"] == [
        {"max_limit": 10_000, "first_start": 2},
        {"max_limit": 20_000, "first_start": 10_001},
    ]
    # Every start is counted exactly once; nothing before 10,001 is reconsidered.
    assert sum(second["outcomes"].values()) == 20_000 - 1
    assert second["outcomes"]["out_of_range"] >= first["outcomes"]["out_of_range"]
    assert second["parameters"] == {"max_steps": 10_000, "scan_block_size": 2_500, "growth_chunk": 5_000}


def test_resuming_a_finished_hunt_with_same_limit_is_a_no_op(tmp_path):
    first = hunt_sociable_cycles(max_limit=5_000, checkpoint_dir=tmp_path, **HUNT)
    again = hunt_sociable_cycles(max_limit=5_000, checkpoint_dir=tmp_path, **HUNT)
    assert again["outcomes"] == first["outcomes"]
    assert again["limit_history"] == first["limit_history"]
