# Zano Payment URI Toolkit

A clean, open-source Python developer toolkit and CLI for the [Zano](https://zano.org/) privacy blockchain ecosystem.

It helps developers and merchants:
- validate Zano recipients (standard addresses, integrated addresses, aliases),
- build `zano:` payment URIs (with optional terminal QR codes),
- convert USD invoice amounts into ZANO using live price data (with offline/manual fallback),
- generate structured JSON payment requests for merchant workflows.

> This toolkit focuses on payment request generation and validation. It does **not** hold keys, sign transactions, or confirm on-chain settlements.

## Features

- **Recipient validation**: `Zx...` standard addresses, `iZ...` integrated addresses, and `@alias` names.
- **Payment URI builder**: Generates `zano:<recipient>?amount=<...>&comment=<...>` URIs with safe URL encoding.
- **Terminal QR codes**: Renders scannable ASCII QR codes for quick merchant checkout.
- **USD → ZANO conversion**: Fetches live ZANO/USD price from CoinGecko (or accepts a manual price for offline use) and adds a configurable fee buffer (default `0.11 ZANO`).
- **Merchant invoice JSON**: Produces structured payment requests with invoice ID, amounts, URI, expiry, and verification instructions.
- **CLI + Python API**: Use from shell scripts or import as a library.

## Project Structure

```text
zano-payment-uri-toolkit/
├── cli.py
├── zano_toolkit/
│   ├── __init__.py
│   ├── validator.py      # Address/alias validation
│   ├── uri_builder.py    # Zano URI + ASCII QR generation
│   ├── converter.py      # Live USD/ZANO conversion + fee buffer
│   └── invoice.py        # Structured merchant invoice generation
├── tests/
│   └── test_toolkit.py
├── README.md
├── LICENSE
├── pyproject.toml
└── requirements.txt
```

## Requirements

- Python 3.9+
- Dependencies:
  - `requests` (live price lookup)
  - `qrcode` (terminal QR rendering)

## Installation

### From source (recommended for development)

```bash
git clone https://github.com/<your-org>/zano-payment-uri-toolkit.git
cd zano-payment-uri-toolkit
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Install as a package

```bash
pip install .
```

After package install, the `zano-toolkit` command is available (or run via `python cli.py ...` from the repo).

## CLI Usage

### 1) Validate a recipient

```bash
python cli.py validate @merchant.shop_1
```

Sample output:

```text
VALID
  Kind:       alias
  Normalized: @merchant.shop_1
```

Validate a standard address:

```bash
python cli.py validate Zx11111111111111111111111111111111111111111111111111111111111111
```

### 2) Build a payment URI (optionally with QR)

```bash
python cli.py uri --to @merchant.shop_1 --amount 1.25 --comment "Order #42: coffee"
```

Sample output:

```text
Zano Payment Request
  Recipient: @merchant.shop_1 (alias)
  Amount:    1.25 ZANO
  Comment:   Order #42: coffee
  URI:       zano:@merchant.shop_1?amount=1.25&comment=Order%20%2342%3A%20coffee
```

Generate a terminal QR code (scannable in supported wallets):

```bash
python cli.py uri --to @merchant.shop_1 --amount 1.25 --comment "Order #42" --qr
```

Sample output (QR truncated for readability):

```text
Zano Payment Request
  Recipient: @merchant.shop_1 (alias)
  Amount:    1.25 ZANO
  Comment:   Order #42
  URI:       zano:@merchant.shop_1?amount=1.25&comment=Order%20%2342

Scan QR (terminal):
█████████████████████████
█ ▄▄▄▄▄ █▀ █▀▄█ ▄▄▄▄▄ █
█ █   █ █▀▀▀█ █ █   █ █
...
```

### 3) Convert USD to ZANO

Live price (CoinGecko):

```bash
python cli.py convert --usd 25
```

Sample output (values vary with market price):

```text
Zano Conversion
  USD amount:      $25
  ZANO price:      $1.23 (source: https://api.coingecko.com/api/v3/simple/price)
  ZANO amount:     20.325203252033 ZANO
  Fee buffer:      0.11 ZANO
  Total to send:   20.435203252033 ZANO
```

Offline/manual price (no network call):

```bash
python cli.py convert --usd 25 --price 1.25 --fee-buffer 0.11
```

Sample output:

```text
Zano Conversion
  USD amount:      $25
  ZANO price:      $1.25 (source: manual)
  ZANO amount:     20 ZANO
  Fee buffer:      0.11 ZANO
  Total to send:   20.11 ZANO
```

### 4) Generate a merchant invoice (JSON)

```bash
python cli.py invoice --to @merchant.shop_1 --usd 25 --order-id ORDER-123 --comment "Order #123"
```

For deterministic/offline invoicing, pass a manual price:

```bash
python cli.py invoice --to @merchant.shop_1 --usd 25 --price 1.25 --order-id ORDER-123 --comment "Order #123"
```

Sample output:

```json
{
  "version": "1.0",
  "invoice_id": "inv_a1b2c3d4e5f6g7h8",
  "order_id": "ORDER-123",
  "status": "pending",
  "created_at": "2026-01-01T12:00:00Z",
  "expires_at": "2026-01-01T12:30:00Z",
  "recipient": {
    "value": "@merchant.shop_1",
    "kind": "alias"
  },
  "amounts": {
    "usd": "25",
    "zano": "20",
    "fee_buffer_zano": "0.11",
    "total_zano": "20.11",
    "zano_price_usd": "1.25",
    "price_source": "manual"
  },
  "payment_uri": "zano:@merchant.shop_1?amount=20.11&comment=Order%20%23123",
  "comment": "Order #123",
  "verification": {
    "method": "manual",
    "instructions": [
      "Open a Zano wallet and send the exact total_zano amount to the recipient.",
      "Use the payment URI or scan the QR code to pre-fill the transfer.",
      "After broadcast, confirm the transaction in your wallet history.",
      "For merchant-side reconciliation, match the invoice_id/order_id and verify the received amount and recipient.",
      "If using an alias, ensure it resolves to the expected address in the official Zano ecosystem before sending."
    ],
    "notes": "This toolkit generates payment requests only; on-chain confirmation requires wallet/node integration."
  }
}
```

## Python API

```python
from zano_toolkit import (
    validate_recipient,
    build_payment_uri,
    generate_qr_ascii,
    usd_to_zano,
    generate_invoice,
)

# Validate
res = validate_recipient("@merchant.shop_1")
print(res.kind, res.normalized)

# Build URI
uri = build_payment_uri("@merchant.shop_1", "1.25", comment="Order #42")
print(uri)

# Convert USD -> ZANO (manual price for offline/deterministic use)
conv = usd_to_zano("25", price_usd="1.25", fee_buffer_zano="0.11")
print(conv.total_zano)

# Generate invoice
invoice = generate_invoice("@merchant.shop_1", "25", order_id="ORDER-123", price_usd="1.25")
```

## Merchant Integration Guide

1. **Create an order** in your system and compute the fiat amount (USD).
2. **Generate an invoice** with `invoice --to <your_alias_or_address> --usd <amount> --order-id <id>`.
   - Use `--price` if you need deterministic pricing (e.g., price locked at checkout).
   - Use live pricing (no `--price`) for quick quotes.
3. **Display the payment URI / QR** to the customer (from the invoice `payment_uri`, or via `uri --qr`).
4. **Collect payment** in the customer's Zano wallet using the URI/QR (prefills recipient/amount/comment).
5. **Verify payment**:
   - Confirm the transaction in your wallet/node.
   - Match by `order_id`/`invoice_id` and expected `total_zano` amount.
   - Treat the invoice as expired after `expires_at` and re-quote if needed.
6. **Fulfill the order** after confirmation according to your risk policy (e.g., required confirmations).

### Notes on fees & amounts
- The toolkit adds a configurable fee buffer (default `0.11 ZANO`) to `total_zano` to help cover typical network/alias-related fees.
- For production, confirm your fee policy and confirmation thresholds based on your risk tolerance and current Zano network conditions.

### Validation scope
- Address/alias validation in this toolkit is **format-level** (prefix/charset/length/pattern checks).
- It does not perform full cryptographic checksum validation or on-chain alias resolution. For high-assurance flows, verify via official Zano wallet/node tooling.

## Development

Run tests:

```bash
python -m unittest discover -s tests -v
```

Run a quick CLI smoke test:

```bash
python cli.py --help
python cli.py validate @demo_merchant
python cli.py uri --to @demo_merchant --amount 1.5 --comment "demo" --qr
python cli.py convert --usd 10 --price 2
python cli.py invoice --to @demo_merchant --usd 10 --price 2 --order-id DEMO-1
```

## Security & Privacy

- No secrets, API keys, or private keys are required or stored.
- Live price lookups use a public CoinGecko endpoint; use `--price` for offline mode.
- Review and audit before production use, especially around pricing, confirmation, and reconciliation logic.

## License

MIT - see [LICENSE](./LICENSE).
