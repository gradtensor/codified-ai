"""In-memory registry of candidate and promoted programs."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Program:
    program_id: str
    version: int
    fingerprint: str
    family_labels: list[str]
    source: str
    program_hash: str
    status: str  # candidate, shadow, promoted, demoted
    envelope: dict[str, Any]
    record: dict[str, Any] | None = None
    recent_events: list[str] = field(default_factory=list)  # hit, miss, guard_fail
    last_week_hits: int = 0
    this_week_hits: int = 0
    this_week_family: int = 0


class Registry:
    def __init__(self) -> None:
        self.programs: dict[str, Program] = {}

    def add(self, program: Program) -> None:
        self.programs[program.program_id] = program

    def promoted(self) -> list[Program]:
        return [p for p in self.programs.values() if p.status == "promoted"]

    def by_fingerprint(self, fingerprint: str) -> Program | None:
        for program in self.promoted():
            values = []
            for shape in program.envelope.get("shapes", []):
                values.extend(shape.get("values") or [])
            if fingerprint in values:
                return program
        return None

    def family_candidates(self, labels: list[str], min_jaccard: float = 0.6) -> list[Program]:
        wanted = set(labels)
        found: list[Program] = []
        for program in self.promoted():
            have = set(program.family_labels)
            union = wanted | have
            if not union:
                continue
            if len(wanted & have) / len(union) >= min_jaccard:
                found.append(program)
        return found
