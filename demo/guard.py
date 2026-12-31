"""Runtime guard: schema and invariant checks on a codified program output."""

from __future__ import annotations

from typing import Any

from demo.contract import guard_ok


def check_output(output: Any) -> tuple[bool, list[str]]:
    return guard_ok(output)
