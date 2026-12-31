import unittest

from demo.fingerprint import fingerprint, label_tokens
from demo.registry import Program, Registry
from demo.router import route
from demo.signing import sha256_text


SAMPLE = """Northwind Ltd
INVOICE

Invoice Number: V00-01001
Invoice Date: 2026-01-06
Currency: USD

Description               Qty   Unit Price       Amount
Steel bracket               2        10.00        20.00

Net Amount: 20.00
Tax: 0.00
Total: USD 20.00
"""

OTHER = """Vendor: Contoso Inc
Invoice No: V01-01002
Date: 08/01/2026
Currency: EUR
Lines:
- LED panel | Quantity 1 | 10.00 | 10.00
Subtotal: 10.00
VAT: 0.50
Amount Due: 10.50
"""


def _program(text: str, status: str = "promoted") -> Program:
    fp = fingerprint(text)
    return Program(
        program_id="prog.test",
        version=1,
        fingerprint=fp,
        family_labels=label_tokens(text),
        source="def parse(text):\n    return {}\n",
        program_hash=sha256_text("x"),
        status=status,
        envelope={"shapes": [{"kind": "fingerprint", "values": [fp]}]},
    )


class RouterTests(unittest.TestCase):
    def test_routes_to_program_when_fingerprint_in_envelope(self):
        registry = Registry()
        registry.add(_program(SAMPLE))
        decision = route(SAMPLE, registry)
        self.assertEqual(decision.action, "run_program")
        self.assertIsNotNone(decision.program)

    def test_calls_model_when_no_program(self):
        registry = Registry()
        decision = route(SAMPLE, registry)
        self.assertEqual(decision.action, "call_model")

    def test_envelope_miss_when_family_matches_but_fingerprint_does_not(self):
        registry = Registry()
        registry.add(_program(SAMPLE))
        drifted = SAMPLE.replace("INVOICE", "*** REVISED BILLING FORMAT ***\nINVOICE")
        # Force a different exact fingerprint while keeping labels similar.
        if fingerprint(drifted) == fingerprint(SAMPLE):
            drifted = SAMPLE + "\nLines:\n"
        decision = route(drifted, registry)
        self.assertIn(decision.action, {"envelope_miss", "call_model"})
        if decision.action == "envelope_miss":
            self.assertEqual(decision.reason, "family_match_outside_envelope")

    def test_demoted_program_is_not_used(self):
        registry = Registry()
        registry.add(_program(SAMPLE, status="demoted"))
        decision = route(SAMPLE, registry)
        self.assertEqual(decision.action, "call_model")


if __name__ == "__main__":
    unittest.main()
