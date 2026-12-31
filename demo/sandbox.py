"""Run a candidate parser in a restricted subprocess."""

from __future__ import annotations

import json
import subprocess
import sys
from typing import Any

from demo.config import PARSER_TIMEOUT_SEC


def run_parser(source: str, text: str, timeout: float = PARSER_TIMEOUT_SEC) -> tuple[dict[str, Any] | None, str | None]:
    payload = json.dumps({"source": source, "text": text})
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "demo.sandbox_runner"],
            input=payload,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return None, "timeout"
    if proc.returncode != 0 and not proc.stdout:
        return None, proc.stderr.strip() or f"exit {proc.returncode}"
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return None, "parser runner returned non-JSON"
    if not data.get("ok"):
        return None, str(data.get("error") or "parser failed")
    output = data.get("output")
    if not isinstance(output, dict):
        return None, "parser output is not an object"
    return output, None
