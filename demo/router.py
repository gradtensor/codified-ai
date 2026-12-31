"""Router: send a request to a promoted program only inside its coverage envelope."""

from __future__ import annotations

from dataclasses import dataclass

from demo.fingerprint import fingerprint, label_tokens
from demo.registry import Program, Registry


@dataclass
class RouteDecision:
    action: str  # run_program, call_model, envelope_miss
    fingerprint: str
    labels: list[str]
    program: Program | None
    reason: str
    jaccard: float = 0.0


def route(text: str, registry: Registry) -> RouteDecision:
    fp = fingerprint(text)
    labels = label_tokens(text)
    program = registry.by_fingerprint(fp)
    if program is not None:
        return RouteDecision("run_program", fp, labels, program, "fingerprint_in_envelope")
    family = registry.family_candidates(labels)
    if family:
        program = family[0]
        wanted = set(labels)
        have = set(program.family_labels)
        union = wanted | have
        jaccard = (len(wanted & have) / len(union)) if union else 0.0
        return RouteDecision(
            "envelope_miss",
            fp,
            labels,
            program,
            "family_match_outside_envelope",
            jaccard=jaccard,
        )
    return RouteDecision("call_model", fp, labels, None, "no_promoted_program")
