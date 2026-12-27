# -*- coding: utf-8 -*-
"""Unit tests for compute_payable_rounding_adjustment (KSA_FIX_52).

Standalone unittest (does not require a live Frappe site) by verifying the
rounding logic directly against the exact function AST extracted from
e_invoice_output_model.py.
"""
import ast
import logging
import unittest
from pathlib import Path


def _load_helper():
    src_path = (
        Path(__file__).resolve().parents[1] / "output_models" / "e_invoice_output_model.py"
    )
    tree = ast.parse(src_path.read_text(encoding="utf-8"), filename=str(src_path))
    fn_node = next(
        n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "compute_payable_rounding_adjustment"
    )
    mod = ast.Module(body=[fn_node], type_ignores=[])
    ns = {"logger": logging.getLogger("test_payable_rounding")}
    exec(compile(mod, str(src_path), "exec"), ns)
    return ns["compute_payable_rounding_adjustment"]


compute_payable_rounding_adjustment = _load_helper()


class _FakeDoc:
    def __init__(self, doctype="POS Invoice", grand_total=0.0, rounding_adjustment=0.0, name="INV-0001"):
        self.doctype = doctype
        self.grand_total = grand_total
        self.rounding_adjustment = rounding_adjustment
        self.name = name


class TestPayableRounding(unittest.TestCase):
    def test_240_vs_240_05(self):
        adj = compute_payable_rounding_adjustment(_FakeDoc(grand_total=240.00), 240.05)
        self.assertEqual(adj, -0.05)
        self.assertEqual(round(240.05 + adj, 2), 240.00)

    def test_942_vs_941_98(self):
        adj = compute_payable_rounding_adjustment(_FakeDoc(grand_total=942.00), 941.98)
        self.assertEqual(adj, 0.02)
        self.assertEqual(round(941.98 + adj, 2), 942.00)

    def test_5026_vs_5026_04(self):
        adj = compute_payable_rounding_adjustment(_FakeDoc(grand_total=5026.00), 5026.04)
        self.assertEqual(adj, -0.04)
        self.assertEqual(round(5026.04 + adj, 2), 5026.00)

    def test_return_negative_total(self):
        adj = compute_payable_rounding_adjustment(_FakeDoc(grand_total=-240.00), 240.05)
        self.assertEqual(adj, -0.05)
        self.assertEqual(round(240.05 + adj, 2), 240.00)

    def test_zero_diff_no_rounding_element(self):
        adj = compute_payable_rounding_adjustment(_FakeDoc(grand_total=26.00), 26.00)
        self.assertEqual(adj, 0)
        self.assertFalse(bool(adj))

    def test_rounded_total_enabled_preserves_existing(self):
        adj = compute_payable_rounding_adjustment(
            _FakeDoc(grand_total=240.05, rounding_adjustment=-0.05), 240.05
        )
        self.assertEqual(adj, -0.05)

    def test_prepayment_subtracts_after_rounding(self):
        # e_invoice_output_model.py sets payable = grand_total_xml + rounding,
        # then service.py:update_result subtracts prepaid_amount.
        xml_grand = 240.05
        prepaid = 100.00
        adj = compute_payable_rounding_adjustment(_FakeDoc("Sales Invoice", grand_total=240.00), xml_grand)
        self.assertEqual(adj, -0.05)
        payable_before_prepaid = round(xml_grand + adj, 2)
        payable_after_prepaid = round(payable_before_prepaid - prepaid, 2)
        self.assertEqual(payable_after_prepaid, 140.00)

    def test_diff_over_cap_logged_and_skipped(self):
        with self.assertLogs("test_payable_rounding", level="WARNING") as cm:
            adj = compute_payable_rounding_adjustment(_FakeDoc(grand_total=240.00), 240.75)
        self.assertEqual(adj, 0)
        self.assertTrue(any("Skipped PayableRoundingAmount=-0.75" in msg for msg in cm.output))

    def test_payment_entry_untouched(self):
        adj = compute_payable_rounding_adjustment(
            _FakeDoc("Payment Entry", grand_total=100.00, rounding_adjustment=-0.02), 100.05
        )
        self.assertEqual(adj, 0)


if __name__ == "__main__":
    unittest.main()
