"""Gateway: every invoice passes through routing, program or model, and the guard."""

from __future__ import annotations

import time
from typing import Any

from demo.contract import accuracy_against_truth
from demo.drift import record_event
from demo.guard import check_output
from demo.model import estimate_cost_usd
from demo.registry import Registry
from demo.router import route
from demo.sandbox import run_parser


class Gateway:
    def __init__(self, registry: Registry, model) -> None:
        self.registry = registry
        self.model = model
        self.traces: list[dict[str, Any]] = []

    def handle(self, invoice) -> dict[str, Any]:
        t0 = time.perf_counter()
        decision = route(invoice.text, self.registry)
        served_by = "model"
        fallback_reason = None
        program_id = None
        model_called = False
        prompt_tokens = 0
        completion_tokens = 0
        output = None
        model_output = None

        if decision.action == "run_program" and decision.program is not None:
            program = decision.program
            program_id = program.program_id
            program.this_week_hits += 1
            program.this_week_family += 1
            parsed, error = run_parser(program.source, invoice.text)
            ok, problems = check_output(parsed) if parsed is not None else (False, [error or "parser_failed"])
            if ok:
                output = parsed
                served_by = "codified"
                record_event(program, "hit")
            else:
                fallback_reason = "guard:" + ",".join(problems[:4])
                record_event(program, "guard_fail")
        elif decision.action == "envelope_miss" and decision.program is not None:
            program = decision.program
            program_id = program.program_id
            program.this_week_family += 1
            fallback_reason = "envelope_miss"
            # Count a miss toward demotion only when the label vocabulary is
            # almost the same. A looser family match still falls back to the
            # model, but it does not by itself demote an unrelated program.
            if decision.jaccard >= 0.9:
                record_event(program, "envelope_miss")

        if served_by != "codified":
            result = self.model.extract(invoice.text)
            model_called = True
            model_output = result.output
            output = result.output
            prompt_tokens = result.prompt_tokens
            completion_tokens = result.completion_tokens
            model_latency = result.latency_ms
        else:
            model_latency = 0.0

        latency_ms = (time.perf_counter() - t0) * 1000
        truth_acc = accuracy_against_truth(output, invoice.truth) if output else {"parity": 0.0}
        event = {
            "trace_id": invoice.invoice_id,
            "week": invoice.week,
            "input_text": invoice.text,
            "fingerprint": decision.fingerprint,
            "labels": decision.labels,
            "route": decision.action,
            "served_by": served_by,
            "program_id": program_id,
            "fallback_reason": fallback_reason,
            "model_called": model_called,
            "model_output": model_output if model_called else None,
            "output": output,
            "latency_ms": latency_ms,
            "model_latency_ms": model_latency,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "est_cost_usd": estimate_cost_usd(prompt_tokens, completion_tokens),
            "accuracy_vs_truth": truth_acc["parity"],
            # truth is stored only for evaluation after the fact
            "truth": invoice.truth,
        }
        if model_called:
            self.traces.append(
                {
                    "trace_id": invoice.invoice_id,
                    "week": invoice.week,
                    "input_text": invoice.text,
                    "fingerprint": decision.fingerprint,
                    "labels": decision.labels,
                    "model_output": model_output,
                }
            )
        return event
