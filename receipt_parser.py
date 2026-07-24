'''Summarize Ethereum-style transaction receipts from JSON files.'''

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Sequence


class ReceiptError(ValueError):
    '''Raised when a receipt file or receipt field cannot be parsed.'''


@dataclass(frozen=True)
class ReceiptSummary:
    '''Printable summary for one transaction receipt.'''

    transaction_hash: str
    status: str
    gas_used: int
    log_count: int

    def format_line(self) -> str:
        '''Return one stable line for terminal output.'''
        return (
            f'{self.transaction_hash} status={self.status} '
            f'gas={self.gas_used} logs={self.log_count}'
        )


def parse_quantity(value: Any, field: str = 'quantity') -> int:
    '''Parse a decimal integer or a 0x-prefixed hex quantity.'''
    if isinstance(value, bool):
        raise ReceiptError(f'{field} must be a number, not a boolean')
    if isinstance(value, int):
        if value < 0:
            raise ReceiptError(f'{field} must not be negative')
        return value
    if not isinstance(value, str):
        raise ReceiptError(f'{field} must be a string or integer')
    text = value.strip()
    if not text:
        raise ReceiptError(f'{field} must not be empty')
    try:
        number = int(text, 16) if text.lower().startswith('0x') else int(text, 10)
    except ValueError as exc:
        raise ReceiptError(f'{field} is not a valid quantity: {value!r}') from exc
    if number < 0:
        raise ReceiptError(f'{field} must not be negative')
    return number


def normalize_status(value: Any) -> str:
    '''Map receipt status values to success, failed, or unknown.'''
    if value is None:
        return 'unknown'
    if isinstance(value, bool):
        return 'success' if value else 'failed'
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {'success', 'failed'}:
            return lowered
        if lowered in {'unknown', ''}:
            return 'unknown'
    number = parse_quantity(value, 'status')
    if number == 1:
        return 'success'
    if number == 0:
        return 'failed'
    return f'unknown({number})'


def receipt_items(payload: Any) -> list[dict[str, Any]]:
    '''Return the receipt objects from a top-level array or wrapper object.'''
    if isinstance(payload, list):
        items = payload
    elif isinstance(payload, dict) and isinstance(payload.get('receipts'), list):
        items = payload['receipts']
    else:
        raise ReceiptError('expected a receipt array or an object with a receipts array')
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            raise ReceiptError(f'receipt {index} is not a JSON object')
    return items


def load_receipts(path: Path) -> list[dict[str, Any]]:
    '''Read and validate a JSON receipt file from disk.'''
    try:
        raw = path.read_text(encoding='utf-8')
    except OSError as exc:
        raise ReceiptError(f'could not read {path}: {exc}') from exc
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ReceiptError(f'invalid JSON in {path}: {exc.msg}') from exc
    return receipt_items(payload)


def summarize_receipt(receipt: dict[str, Any], index: int) -> ReceiptSummary:
    '''Build a summary from one receipt object.'''
    raw_hash = receipt.get('transactionHash') or receipt.get('hash')
    transaction_hash = raw_hash.strip() if isinstance(raw_hash, str) else ''
    if not transaction_hash:
        transaction_hash = f'receipt-{index}'
    gas_used = parse_quantity(receipt.get('gasUsed', 0), 'gasUsed')
    status = normalize_status(receipt.get('status'))
    logs = receipt.get('logs', [])
    if logs is None:
        logs = []
    if not isinstance(logs, list):
        raise ReceiptError(f'logs must be an array for receipt {index}')
    return ReceiptSummary(transaction_hash, status, gas_used, len(logs))


def summarize_receipts(receipts: Iterable[dict[str, Any]]) -> list[ReceiptSummary]:
    '''Summarize every receipt in order.'''
    return [summarize_receipt(receipt, index) for index, receipt in enumerate(receipts)]


def failed_only(summaries: Iterable[ReceiptSummary]) -> list[ReceiptSummary]:
    '''Keep only summaries whose status is failed.'''
    return [summary for summary in summaries if summary.status == 'failed']


def build_parser() -> argparse.ArgumentParser:
    '''Create the command line parser.'''
    parser = argparse.ArgumentParser(
        prog='receipt',
        description='Summarize transaction receipts from a JSON file.',
    )
    parser.add_argument('path', type=Path, help='JSON file containing receipts')
    parser.add_argument(
        '--failed-only',
        action='store_true',
        help='print only receipts with failed status',
    )
    return parser


def run(path: Path, only_failed: bool = False) -> list[ReceiptSummary]:
    '''Load a file and return printable summaries.'''
    summaries = summarize_receipts(load_receipts(path))
    if only_failed:
        return failed_only(summaries)
    return summaries


def main(argv: Sequence[str] | None = None) -> int:
    '''Run the command line interface.'''
    args = build_parser().parse_args(argv)
    try:
        summaries = run(args.path, args.failed_only)
    except ReceiptError as exc:
        print(f'receipt: {exc}', file=sys.stderr)
        return 1
    for summary in summaries:
        print(summary.format_line())
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
