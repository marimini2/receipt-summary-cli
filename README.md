# receipt-summary-cli

Parse Ethereum-style transaction receipts from JSON and print gas used plus log counts.

```bash
python -m receipt_parser receipts.json --failed-only
```

Input can be a JSON array or an object with a `receipts` array. Each receipt needs `gasUsed` and may include `status` and `logs`.

- `gasUsed` accepts hex quantities and integers.
- `--failed-only` keeps receipts with status `0x0`.
- Output is one line per receipt: hash, status, gas, logs.

Run tests:

```bash
python -m unittest discover -s tests
```
