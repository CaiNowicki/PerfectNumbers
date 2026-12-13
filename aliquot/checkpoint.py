"""Save and resume long cycle hunts.

A checkpoint is two files in one directory:

* ``divisor_sums.bin`` - the divisor-sum table as raw ``array('Q')`` bytes;
* ``hunt_state.json``  - where the scan got to, what it found, and how many
  table entries it relies on.

Consistency rules:

1. Each file is written to a temporary name, flushed to disk, then atomically
   renamed, so a crash never leaves a half-written file under the real name.
2. The table is always committed *before* the state. A crash between the two
   renames leaves a new table with the old state. That is safe: s(n) never
   changes, so a longer table is a valid superset of the one the old state
   used.
3. On load, the state's ``table_entries`` must not exceed the table on disk,
   the file size must be a whole number of entries, and the byte order must
   be recognised. Otherwise :class:`CheckpointError` is raised instead of
   resuming from inconsistent data.
"""

import json
import os
import sys
from array import array
from pathlib import Path
from typing import Any, Optional, Union

PathLike = Union[str, os.PathLike]

TABLE_FILENAME = "divisor_sums.bin"
STATE_FILENAME = "hunt_state.json"
FORMAT_VERSION = 2


class CheckpointError(RuntimeError):
    """The checkpoint on disk is missing pieces or inconsistent."""


class IncompatibleCheckpointError(CheckpointError):
    """The checkpoint is valid but was made with different search parameters."""


def checkpoint_paths(directory: PathLike) -> tuple[Path, Path]:
    """Return ``(table_path, state_path)`` inside ``directory``."""
    directory = Path(directory)
    return directory / TABLE_FILENAME, directory / STATE_FILENAME


def _write_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def save_divisor_table(table: array, path: PathLike) -> None:
    """Write ``table`` to ``path`` atomically (native byte order)."""
    _write_atomic(Path(path), table.tobytes())


def load_divisor_table(path: PathLike, byteorder: str = sys.byteorder) -> Optional[array]:
    """Read a table written by :func:`save_divisor_table`; None if the file is missing.

    ``byteorder`` is the order the file was written in; it is swapped if it
    differs from this machine's.
    """
    path = Path(path)
    if not path.exists():
        return None

    table = array("Q")
    size = path.stat().st_size
    if size % table.itemsize:
        raise CheckpointError(f"{path} is {size} bytes, not a whole number of 8-byte entries")
    with open(path, "rb") as f:
        table.fromfile(f, size // table.itemsize)

    if byteorder not in ("little", "big"):
        raise CheckpointError(f"unknown byte order {byteorder!r}")
    if byteorder != sys.byteorder:
        table.byteswap()
    return table


def save_state(state: dict[str, Any], path: PathLike) -> None:
    """Write ``state`` as JSON atomically."""
    _write_atomic(Path(path), json.dumps(state, indent=2).encode())


def load_state(path: PathLike) -> Optional[dict[str, Any]]:
    """Read a JSON state file; None if it is missing."""
    path = Path(path)
    if not path.exists():
        return None
    with open(path) as f:
        return json.load(f)


def save_checkpoint(directory: PathLike, table: array, state: dict[str, Any]) -> None:
    """Save the table, then the state, so the pair on disk is always consistent."""
    table_path, state_path = checkpoint_paths(directory)
    save_divisor_table(table, table_path)
    save_state(
        {
            **state,
            "format_version": FORMAT_VERSION,
            "table_entries": len(table),
            "byteorder": sys.byteorder,
        },
        state_path,
    )


def load_checkpoint(directory: PathLike) -> tuple[Optional[array], Optional[dict[str, Any]]]:
    """Load ``(table, state)`` from ``directory``, checking they belong together.

    Either may be None if nothing was saved yet. A table without a state is
    returned on its own (it is still valid data); a state without a usable
    table raises :class:`CheckpointError`.
    """
    table_path, state_path = checkpoint_paths(directory)
    state = load_state(state_path)
    byteorder = state.get("byteorder", sys.byteorder) if state else sys.byteorder
    table = load_divisor_table(table_path, byteorder=byteorder)

    if state is None:
        return table, None

    version = state.get("format_version")
    if version != FORMAT_VERSION:
        raise CheckpointError(f"unsupported checkpoint format {version!r} in {state_path}")
    if table is None:
        raise CheckpointError(f"{state_path} exists but {table_path} is missing")
    if len(table) < state["table_entries"]:
        raise CheckpointError(
            f"{table_path} has {len(table):,} entries but the state needs "
            f"{state['table_entries']:,}"
        )
    return table, state
