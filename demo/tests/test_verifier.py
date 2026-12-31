import unittest

from demo.extract import extract_invoice
from demo.signing import verify_signature
from demo.verifier import verify_parser


PARSER = '''
def parse(text: str) -> dict:
    # Tiny parser used only by the unit test. It expects a fixed fixture invoice.
    return {
        "vendor_name": "Northwind Ltd",
        "invoice_number": "V00-01001",
        "invoice_date": "2026-01-06",
        "currency": "USD",
        "subtotal": 20.0,
        "tax_total": 0.0,
        "total": 20.0,
        "line_items": [
            {"description": "Steel bracket", "qty": 2.0, "unit_price": 10.0, "amount": 20.0}
        ],
    }
'''

BAD_PARSER = '''
def parse(text: str) -> dict:
    return {
        "vendor_name": "Wrong",
        "invoice_number": "NOPE",
        "invoice_date": "2026-01-06",
        "currency": "USD",
        "subtotal": 1.0,
        "tax_total": 0.0,
        "total": 1.0,
        "line_items": [
            {"description": "x", "qty": 1.0, "unit_price": 1.0, "amount": 1.0}
        ],
    }
'''

TEXT = """Northwind Ltd
Invoice Number: V00-01001
Invoice Date: 2026-01-06
Currency: USD
Steel bracket  2  10.00  20.00
Net Amount: 20.00
Tax: 0.00
Total: 20.00
"""


def _trace(i: int) -> dict:
    output = extract_invoice(TEXT)
    # The fixture extractor may not match the tiny parser exactly; pin the oracle
    # to the parser's intended output so the unit test checks the verifier, not OCR.
    oracle = {
        "vendor_name": "Northwind Ltd",
        "invoice_number": "V00-01001",
        "invoice_date": "2026-01-06",
        "currency": "USD",
        "subtotal": 20.0,
        "tax_total": 0.0,
        "total": 20.0,
        "line_items": [
            {"description": "Steel bracket", "qty": 2.0, "unit_price": 10.0, "amount": 20.0}
        ],
    }
    return {
        "trace_id": f"T{i}",
        "input_text": TEXT,
        "model_output": oracle,
    }


class VerifierTests(unittest.TestCase):
    def test_matching_parser_passes_and_is_signed(self):
        holdout = [_trace(i) for i in range(5)]
        record = verify_parser(
            PARSER,
            holdout,
            program_id="prog.test",
            program_version=1,
            oracle_model="mock",
            oracle_version="1",
            fingerprint="fp:test",
            envelope={"envelope_id": "env.test"},
            dataset_ref="test/holdout",
        )
        self.assertEqual(record["results"]["outcome"], "pass")
        self.assertGreaterEqual(record["results"]["parity"], 0.99)
        self.assertEqual(record["results"]["invariant_violations"], 0)
        self.assertTrue(verify_signature(record))
        self.assertEqual(record["pass_mark"]["min_parity"], 0.99)
        self.assertLess(record["pass_mark"]["fixed_at"], record["created_at"])

    def test_mismatching_parser_fails(self):
        holdout = [_trace(i) for i in range(5)]
        record = verify_parser(
            BAD_PARSER,
            holdout,
            program_id="prog.bad",
            program_version=1,
            oracle_model="mock",
            oracle_version="1",
            fingerprint="fp:test",
            envelope={"envelope_id": "env.test"},
            dataset_ref="test/holdout",
        )
        self.assertEqual(record["results"]["outcome"], "fail")
        self.assertTrue(verify_signature(record))


if __name__ == "__main__":
    unittest.main()
