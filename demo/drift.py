"""Drift monitor: demote a program when envelope misses or guard failures rise."""

from __future__ import annotations

from demo.config import DEMOTION_FAILURE_RATE, DEMOTION_MIN_EVENTS, DEMOTION_WINDOW
from demo.registry import Program, Registry


def record_event(program: Program, kind: str) -> None:
    program.recent_events.append(kind)
    if len(program.recent_events) > DEMOTION_WINDOW:
        program.recent_events = program.recent_events[-DEMOTION_WINDOW:]


def should_demote(program: Program) -> tuple[bool, str]:
    events = program.recent_events[-DEMOTION_WINDOW:]
    bad = [e for e in events if e in {"envelope_miss", "guard_fail"}]
    if len(bad) >= DEMOTION_MIN_EVENTS and events:
        rate = len(bad) / len(events)
        if rate >= DEMOTION_FAILURE_RATE:
            return True, f"failure_rate={rate:.3f}"
    # Distribution shift: the program used to serve traffic, and this week
    # family-similar requests arrived but almost none were inside the envelope.
    if program.last_week_hits >= 8 and program.this_week_family >= 8 and program.this_week_hits == 0:
        return True, "envelope_traffic_collapsed"
    return False, ""


def monitor(registry: Registry) -> list[dict[str, str]]:
    demotions: list[dict[str, str]] = []
    for program in list(registry.promoted()):
        demote, reason = should_demote(program)
        if demote:
            program.status = "demoted"
            demotions.append({"program_id": program.program_id, "reason": reason})
        program.last_week_hits = program.this_week_hits
        program.this_week_hits = 0
        program.this_week_family = 0
    return demotions
