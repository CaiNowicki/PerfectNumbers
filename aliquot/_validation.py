"""Input checks shared by the public functions.

The package's domain is the non-negative integers. Every public function
rejects other inputs the same way:

* a non-integer (including ``float`` and ``str``) raises ``TypeError``;
* a negative integer raises ``ValueError``;
* a value beyond a precomputed table raises ``ValueError`` naming the table's
  limit, rather than an ``IndexError`` from inside the table.

``bool`` is rejected even though it is an ``int`` subclass, because
``proper_divisor_sum_sqrt(True)`` is almost certainly a mistake.
"""

import operator


def non_negative_int(value, name: str = "n") -> int:
    if isinstance(value, bool):
        raise TypeError(f"{name} must be an integer, not bool")
    try:
        value = operator.index(value)
    except TypeError:
        raise TypeError(f"{name} must be an integer, not {type(value).__name__}") from None
    if value < 0:
        raise ValueError(f"{name} must be non-negative, got {value}")
    return value


def within_table(n, table, kind: str) -> int:
    n = non_negative_int(n)
    limit = len(table) - 1
    if n > limit:
        raise ValueError(
            f"n = {n:,} is beyond the {kind} table, which covers 0..{limit:,}; "
            "build a larger table"
        )
    return n
