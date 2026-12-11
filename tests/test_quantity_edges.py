import unittest

from receipt_parser import ReceiptError, parse_quantity


class QuantityEdgeTests(unittest.TestCase):
    def test_rejects_negative_hex(self):
        with self.assertRaises(ReceiptError):
            parse_quantity('-0x1')

    def test_rejects_boolean_values(self):
        with self.assertRaises(ReceiptError):
            parse_quantity(False)

    def test_accepts_uppercase_hex(self):
        self.assertEqual(parse_quantity('0X2A'), 42)
