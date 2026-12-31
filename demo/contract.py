"""Task contract, invariants, and comparison helpers.

Ground truth is never consulted here. The verifier compares a program to
recorded model output. Accuracy against generator truth is evaluation only.
"""

from __future__ import annotations

import datetime as dt
import math
import re
from typing import Any

from demo.config import CONTRACT_ID, CONTRACT_VERSION

REQUIRED_OUTPUT_FIELDS = (
    "vendor_name",
    "invoice_number",
    "invoice_date",
    "currency",
    "subtotal",
    "tax_total",
    "total",
    "line_items",
)

LINE_ITEM_FIELDS = ("description", "qty", "unit_price", "amount")

ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CURRENCY = re.compile(r"^[A-Z]{3}$")

CONTRACT = {
    "contract_id": CONTRACT_ID,
    "version": CONTRACT_VERSION,
    "description": (
        "Extract structured fields from plain-text supplier invoices. "
        "OCR is assumed already done."
    ),
    "input_schema": {
        "type": "object",
        "required": ["document", "source"],
        "properties": {
            "document": {
                "type": "object",
                "properties": {
                    "media_type": {"type": "string"},
                    "text": {"type": "string"},
                },
            },
            "source": {"type": "string"},
        },
    },
    "output_schema": {
        "type": "object",
        "required": list(REQUIRED_OUTPUT_FIELDS),
        "properties": {
            "vendor_name": {"type": "string"},
            "invoice_number": {"type": "string"},
            "invoice_date": {"type": "string", "format": "date"},
            "currency": {"type": "string"},
            "subtotal": {"type": "number"},
            "tax_total": {"type": "number"},
            "total": {"type": "number"},
            "line_items": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": list(LINE_ITEM_FIELDS),
                    "properties": {
                        "description": {"type": "string"},
                        "qty": {"type": "number"},
                        "unit_price": {"type": "number"},
                        "amount": {"type": "number"},
                    },
                },
            },
        },
    },
    "invariants": [
        {
            "id": "line_items_sum_to_subtotal",
            "description": "Line item amounts sum to the subtotal within 0.01.",
        },
        {
            "id": "subtotal_plus_tax_is_total",
            "description": "Subtotal plus tax equals the total within 0.01.",
        },
        {
            "id": "date_valid",
            "description": "invoice_date is a real calendar date in ISO form.",
        },
        {
            "id": "line_amount_matches_qty_price",
            "description": "Each line amount equals qty times unit_price within 0.01.",
        },
    ],
    "fingerprint_hints": ["document.media_type", "layout"],
}


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def schema_errors(output: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(output, dict):
        return ["output is not an object"]
    for field in REQUIRED_OUTPUT_FIELDS:
        if field not in output:
            errors.append(f"missing field {field}")
    if errors:
        return errors
    if not isinstance(output["vendor_name"], str) or not output["vendor_name"].strip():
        errors.append("vendor_name must be a non-empty string")
    if not isinstance(output["invoice_number"], str) or not output["invoice_number"].strip():
        errors.append("invoice_number must be a non-empty string")
    if not isinstance(output["invoice_date"], str) or not ISO_DATE.match(output["invoice_date"]):
        errors.append("invoice_date must be an ISO date string")
    if not isinstance(output["currency"], str) or not CURRENCY.match(output["currency"]):
        errors.append("currency must be a 3-letter code")
    for field in ("subtotal", "tax_total", "total"):
        if not _is_number(output[field]):
            errors.append(f"{field} must be a finite number")
    items = output["line_items"]
    if not isinstance(items, list) or not items:
        errors.append("line_items must be a non-empty array")
        return errors
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            errors.append(f"line_items[{i}] is not an object")
            continue
        if not isinstance(item.get("description"), str) or not str(item.get("description")).strip():
            errors.append(f"line_items[{i}].description must be a non-empty string")
        for field in ("qty", "unit_price", "amount"):
            if not _is_number(item.get(field)):
                errors.append(f"line_items[{i}].{field} must be a finite number")
    return errors


def invariant_errors(output: Any) -> list[str]:
    errors = schema_errors(output)
    if errors:
        return errors
    line_sum = sum(float(item["amount"]) for item in output["line_items"])
    if abs(line_sum - float(output["subtotal"])) > 0.01:
        errors.append("line_items_sum_to_subtotal")
    if abs(float(output["subtotal"]) + float(output["tax_total"]) - float(output["total"])) > 0.01:
        errors.append("subtotal_plus_tax_is_total")
    try:
        dt.date.fromisoformat(output["invoice_date"])
    except ValueError:
        errors.append("date_valid")
    for i, item in enumerate(output["line_items"]):
        expected = float(item["qty"]) * float(item["unit_price"])
        if abs(expected - float(item["amount"])) > 0.01:
            errors.append(f"line_amount_matches_qty_price[{i}]")
    return errors


def guard_ok(output: Any) -> tuple[bool, list[str]]:
    problems = invariant_errors(output)
    return (not problems, problems)


def _norm_text(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value).strip()).lower()


def _num_eq(a: Any, b: Any) -> bool:
    try:
        return abs(float(a) - float(b)) <= 0.01
    except (TypeError, ValueError):
        return False


def field_pairs(output: dict[str, Any]) -> list[tuple[str, Any]]:
    pairs: list[tuple[str, Any]] = [
        ("vendor_name", output.get("vendor_name")),
        ("invoice_number", output.get("invoice_number")),
        ("invoice_date", output.get("invoice_date")),
        ("currency", output.get("currency")),
        ("subtotal", output.get("subtotal")),
        ("tax_total", output.get("tax_total")),
        ("total", output.get("total")),
    ]
    items = output.get("line_items") or []
    if isinstance(items, list):
        for i, item in enumerate(items):
            if not isinstance(item, dict):
                pairs.append((f"line_items[{i}]", item))
                continue
            for field in LINE_ITEM_FIELDS:
                pairs.append((f"line_items[{i}].{field}", item.get(field)))
    pairs.append(("line_items.count", len(items) if isinstance(items, list) else None))
    return pairs


def field_match(name: str, left: Any, right: Any) -> bool:
    if name.endswith(".count") or name in {"subtotal", "tax_total", "total"} or name.endswith(
        (".qty", ".unit_price", ".amount")
    ):
        return _num_eq(left, right)
    if name in {"vendor_name", "invoice_number", "invoice_date", "currency"} or name.endswith(
        ".description"
    ):
        if left is None or right is None:
            return left == right
        return _norm_text(left) == _norm_text(right)
    return left == right


def compare_outputs(program_out: Any, oracle_out: Any) -> dict[str, Any]:
    """Field-level parity of program output against recorded model output."""
    if not isinstance(program_out, dict) or not isinstance(oracle_out, dict):
        return {"matched": 0, "total": 1, "parity": 0.0, "mismatches": ["output_type"]}
    left = dict(field_pairs(program_out))
    right = dict(field_pairs(oracle_out))
    keys = sorted(set(left) | set(right))
    matched = 0
    mismatches: list[str] = []
    for key in keys:
        if key in left and key in right and field_match(key, left[key], right[key]):
            matched += 1
        else:
            mismatches.append(key)
    total = max(len(keys), 1)
    return {
        "matched": matched,
        "total": total,
        "parity": matched / total,
        "mismatches": mismatches,
    }


def accuracy_against_truth(pred: Any, truth: dict[str, Any]) -> dict[str, Any]:
    """Evaluation only. Not used by the verifier or the guard."""
    return compare_outputs(pred, truth)
