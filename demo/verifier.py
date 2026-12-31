"""Verifier: compare a candidate parser to recorded model outputs.

The pass mark is read from config and is fixed before any run. Ground truth
from the generator is not used here.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

from demo.config import (
    CONTRACT_ID,
    CONTRACT_VERSION,
    MAX_INVARIANT_VIOLATION_RATE,
    MIN_FIELD_PARITY,
    PASS_MARK_FIXED_AT,
)
from demo.contract import compare_outputs, invariant_errors
from demo.sandbox import run_parser
from demo.signing import sha256_text, sign_record


PASS_MARK = {
    "fixed_at": PASS_MARK_FIXED_AT,
    "parity_metric": "field_level_match",
    "min_parity": MIN_FIELD_PARITY,
    "max_invariant_violation_rate": MAX_INVARIANT_VIOLATION_RATE,
}


def verify_parser(
    source: str,
    holdout: list[dict[str, Any]],
    *,
    program_id: str,
    program_version: int,
    oracle_model: str,
    oracle_version: str,
    fingerprint: str,
    envelope: dict[str, Any],
    dataset_ref: str,
) -> dict[str, Any]:
    matched = 0
    total = 0
    violations = 0
    failures: list[dict[str, Any]] = []
    for trace in holdout:
        output, error = run_parser(source, trace["input_text"])
        if error or output is None:
            total += 1
            failures.append({"trace_id": trace["trace_id"], "error": error or "no output"})
            violations += 1
            continue
        cmp = compare_outputs(output, trace["model_output"])
        matched += cmp["matched"]
        total += cmp["total"]
        inv = invariant_errors(output)
        if inv:
            violations += 1
            failures.append({"trace_id": trace["trace_id"], "invariants": inv, "mismatches": cmp["mismatches"][:8]})
        elif cmp["parity"] < 1.0:
            failures.append({"trace_id": trace["trace_id"], "mismatches": cmp["mismatches"][:8]})
    parity = (matched / total) if total else 0.0
    violation_rate = (violations / len(holdout)) if holdout else 1.0
    passed = (
        bool(holdout)
        and parity >= MIN_FIELD_PARITY
        and violation_rate <= MAX_INVARIANT_VIOLATION_RATE
    )
    created = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    record = {
        "record_id": f"vr.{program_id}",
        "program_id": program_id,
        "program_version": program_version,
        "program_hash": sha256_text(source),
        "ladder_rung": "pure_code",
        "contract_id": CONTRACT_ID,
        "contract_version": CONTRACT_VERSION,
        "oracle": {
            "kind": "recorded_model_output",
            "model": oracle_model,
            "model_version": oracle_version,
        },
        "datasets": [
            {
                "ref": dataset_ref,
                "hash": sha256_text(",".join(t["trace_id"] for t in holdout)),
                "count": len(holdout),
                "role": "verification",
                "sample_refs": [t["trace_id"] for t in holdout],
            }
        ],
        "pass_mark": dict(PASS_MARK),
        "results": {
            "parity": round(parity, 6),
            "fields_matched": matched,
            "fields_total": total,
            "invariant_violations": violations,
            "invariant_violation_rate": round(violation_rate, 6),
            "outcome": "pass" if passed else "fail",
            "failures": failures[:12],
        },
        "coverage_envelope": envelope.get("envelope_id"),
        "fingerprint": fingerprint,
        "created_at": created,
    }
    return sign_record(record)


def shadow_check(source: str, traces: list[dict[str, Any]]) -> dict[str, Any]:
    matched = 0
    total = 0
    violations = 0
    for trace in traces:
        output, error = run_parser(source, trace["input_text"])
        if error or output is None:
            violations += 1
            total += 1
            continue
        cmp = compare_outputs(output, trace["model_output"])
        matched += cmp["matched"]
        total += cmp["total"]
        if invariant_errors(output):
            violations += 1
    parity = (matched / total) if total else 0.0
    rate = (violations / len(traces)) if traces else 1.0
    passed = bool(traces) and parity >= MIN_FIELD_PARITY and rate <= MAX_INVARIANT_VIOLATION_RATE
    return {"parity": parity, "invariant_violation_rate": rate, "outcome": "pass" if passed else "fail", "count": len(traces)}
