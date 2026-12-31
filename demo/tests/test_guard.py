import unittest

from demo.guard import check_output


GOOD = {
    "vendor_name": "Northwind Ltd",
    "invoice_number": "V00-01001",
    "invoice_date": "2026-01-06",
    "currency": "USD",
    "subtotal": 20.00,
    "tax_total": 1.00,
    "total": 21.00,
    "line_items": [
        {"description": "Steel bracket", "qty": 2, "unit_price": 10.00, "amount": 20.00}
    ],
}


class GuardTests(unittest.TestCase):
    def test_valid_output_passes(self):
        ok, problems = check_output(GOOD)
        self.assertTrue(ok)
        self.assertEqual(problems, [])

    def test_line_sum_mismatch_fails(self):
        bad = dict(GOOD)
        bad["subtotal"] = 19.00
        ok, problems = check_output(bad)
        self.assertFalse(ok)
        self.assertIn("line_items_sum_to_subtotal", problems)

    def test_total_mismatch_fails(self):
        bad = dict(GOOD)
        bad["total"] = 25.00
        ok, problems = check_output(bad)
        self.assertFalse(ok)
        self.assertIn("subtotal_plus_tax_is_total", problems)

    def test_invalid_date_fails(self):
        bad = dict(GOOD)
        bad["invoice_date"] = "2026-13-40"
        ok, problems = check_output(bad)
        self.assertFalse(ok)

    def test_missing_field_fails(self):
        bad = dict(GOOD)
        del bad["currency"]
        ok, problems = check_output(bad)
        self.assertFalse(ok)


if __name__ == "__main__":
    unittest.main()
