"""Restricted subprocess entry point for a candidate parser."""

from __future__ import annotations

import json
import sys


ALLOWED_BUILTINS = {
    "abs": abs,
    "all": all,
    "any": any,
    "bool": bool,
    "dict": dict,
    "enumerate": enumerate,
    "Exception": Exception,
    "float": float,
    "int": int,
    "isinstance": isinstance,
    "len": len,
    "list": list,
    "max": max,
    "min": min,
    "range": range,
    "repr": repr,
    "round": round,
    "set": set,
    "sorted": sorted,
    "str": str,
    "sum": sum,
    "tuple": tuple,
    "ValueError": ValueError,
    "zip": zip,
    "True": True,
    "False": False,
    "None": None,
}


def main() -> int:
    payload = json.loads(sys.stdin.read())
    source = payload["source"]
    text = payload["text"]
    glb: dict = {"__builtins__": dict(ALLOWED_BUILTINS)}
    # Parsers may import a short allow-list.
    import datetime
    import decimal
    import json as json_mod
    import math
    import re
    import typing

    allowed_modules = {
        "re": re,
        "json": json_mod,
        "math": math,
        "datetime": datetime,
        "decimal": decimal,
        "typing": typing,
        "__future__": __import__("__future__"),
        "_strptime": __import__("_strptime"),
    }

    def _import(name, globals=None, locals=None, fromlist=(), level=0):
        if name not in allowed_modules:
            raise ImportError(f"import of {name} is not allowed")
        return allowed_modules[name]

    glb["__builtins__"]["__import__"] = _import
    try:
        exec(compile(source, "<parser>", "exec"), glb, glb)
        parse = glb.get("parse")
        if not callable(parse):
            raise RuntimeError("parser does not define parse(text)")
        result = parse(text)
        sys.stdout.write(json.dumps({"ok": True, "output": result}))
        return 0
    except Exception as exc:  # noqa: BLE001
        sys.stdout.write(json.dumps({"ok": False, "error": str(exc)}))
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
