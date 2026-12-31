import unittest

from demo.drift import monitor, record_event, should_demote
from demo.registry import Program, Registry
from demo.signing import sha256_text


def _program() -> Program:
    return Program(
        program_id="prog.drift",
        version=1,
        fingerprint="fp:old",
        family_labels=["invoice", "date", "total"],
        source="def parse(text):\n    return {}\n",
        program_hash=sha256_text("x"),
        status="promoted",
        envelope={"shapes": [{"kind": "fingerprint", "values": ["fp:old"]}]},
    )


class DemotionTests(unittest.TestCase):
    def test_guard_failures_demote(self):
        program = _program()
        for _ in range(4):
            record_event(program, "hit")
        for _ in range(6):
            record_event(program, "guard_fail")
        demote, reason = should_demote(program)
        self.assertTrue(demote)
        self.assertIn("failure_rate", reason)

    def test_envelope_misses_demote(self):
        program = _program()
        for _ in range(3):
            record_event(program, "hit")
        for _ in range(7):
            record_event(program, "envelope_miss")
        demote, _ = should_demote(program)
        self.assertTrue(demote)

    def test_healthy_program_stays(self):
        program = _program()
        for _ in range(12):
            record_event(program, "hit")
        demote, _ = should_demote(program)
        self.assertFalse(demote)

    def test_monitor_marks_program_demoted(self):
        registry = Registry()
        program = _program()
        registry.add(program)
        for _ in range(8):
            record_event(program, "envelope_miss")
        demotions = monitor(registry)
        self.assertEqual(len(demotions), 1)
        self.assertEqual(program.status, "demoted")
        self.assertEqual(registry.promoted(), [])

    def test_collapsed_envelope_traffic_demotes(self):
        program = _program()
        program.last_week_hits = 20
        program.this_week_hits = 0
        program.this_week_family = 18
        demote, reason = should_demote(program)
        self.assertTrue(demote)
        self.assertEqual(reason, "envelope_traffic_collapsed")


if __name__ == "__main__":
    unittest.main()
