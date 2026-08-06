import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from receipt_parser import (
    ReceiptError,
    failed_only,
    load_receipts,
    main,
    normalize_status,
    parse_quantity,
    summarize_receipt,
    summarize_receipts,
)


class QuantityTests(unittest.TestCase):
    def test_parses_hex_and_decimal(self):
        self.assertEqual(parse_quantity('0x2a'), 42)
        self.assertEqual(parse_quantity('42'), 42)
        self.assertEqual(parse_quantity(7), 7)

    def test_rejects_negative_and_boolean(self):
        with self.assertRaises(ReceiptError):
            parse_quantity(-1)
        with self.assertRaises(ReceiptError):
            parse_quantity(True)

    def test_rejects_bad_text(self):
        with self.assertRaises(ReceiptError):
            parse_quantity('nope')
        with self.assertRaises(ReceiptError):
            parse_quantity('')


class StatusTests(unittest.TestCase):
    def test_maps_known_values(self):
        self.assertEqual(normalize_status('0x1'), 'success')
        self.assertEqual(normalize_status('0x0'), 'failed')
        self.assertEqual(normalize_status(True), 'success')
        self.assertEqual(normalize_status(False), 'failed')
        self.assertEqual(normalize_status(None), 'unknown')

    def test_keeps_unknown_numbers(self):
        self.assertEqual(normalize_status('0x2'), 'unknown(2)')
        self.assertEqual(normalize_status('unknown'), 'unknown')


class SummaryTests(unittest.TestCase):
    def test_formats_hash_gas_and_logs(self):
        receipt = {
            'transactionHash': '0xabc',
            'status': '0x0',
            'gasUsed': '0x5208',
            'logs': [{'index': 1}, {'index': 2}],
        }
        summary = summarize_receipt(receipt, 0)
        self.assertEqual(summary.format_line(), '0xabc status=failed gas=21000 logs=2')

    def test_uses_fallback_hash(self):
        summary = summarize_receipt({'gasUsed': 1}, 3)
        self.assertEqual(summary.transaction_hash, 'receipt-3')

    def test_rejects_non_list_logs(self):
        with self.assertRaises(ReceiptError):
            summarize_receipt({'gasUsed': 1, 'logs': 'bad'}, 0)

    def test_failed_only_filters_status(self):
        summaries = summarize_receipts([
            {'transactionHash': '0x1', 'status': '0x1', 'gasUsed': 1},
            {'transactionHash': '0x2', 'status': '0x0', 'gasUsed': 2},
        ])
        self.assertEqual([item.transaction_hash for item in failed_only(summaries)], ['0x2'])


class FileTests(unittest.TestCase):
    def test_loads_wrapper_and_array(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'receipts.json'
            path.write_text(json.dumps({'receipts': [{'gasUsed': '0x1'}]}), encoding='utf-8')
            self.assertEqual(len(load_receipts(path)), 1)
            path.write_text(json.dumps([{'gasUsed': 2}]), encoding='utf-8')
            self.assertEqual(load_receipts(path)[0]['gasUsed'], 2)

    def test_invalid_json_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'receipts.json'
            path.write_text('{bad json', encoding='utf-8')
            with self.assertRaises(ReceiptError):
                load_receipts(path)


class CliTests(unittest.TestCase):
    def test_main_prints_failed_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'receipts.json'
            payload = [
                {'transactionHash': '0x1', 'status': '0x1', 'gasUsed': '0x10', 'logs': []},
                {'transactionHash': '0x2', 'status': '0x0', 'gasUsed': '0x20', 'logs': [{}]},
            ]
            path.write_text(json.dumps(payload), encoding='utf-8')
            out = io.StringIO()
            with redirect_stdout(out):
                code = main([str(path), '--failed-only'])
            self.assertEqual(code, 0)
            self.assertIn('0x2 status=failed gas=32 logs=1', out.getvalue())
            self.assertNotIn('0x1', out.getvalue())

    def test_main_reports_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'missing.json'
            err = io.StringIO()
            with redirect_stderr(err):
                code = main([str(path)])
            self.assertEqual(code, 1)
            self.assertIn('receipt:', err.getvalue())
