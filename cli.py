#!/usr/bin/env python3
"""Command-line interface for the Zano Payment URI Toolkit."""

from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal

from zano_toolkit.converter import PriceFetchError, format_conversion, usd_to_zano
from zano_toolkit.invoice import generate_invoice, invoice_to_json
from zano_toolkit.uri_builder import build_payment_uri, format_payment_request
from zano_toolkit.validator import ValidationError, validate_recipient


def _cmd_validate(args: argparse.Namespace) -> int:
    try:
        result = validate_recipient(args.address_or_alias)
    except ValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1
    print("VALID")
    print(f"  Kind:       {result.kind}")
    print(f"  Normalized: {result.normalized}")
    return 0


def _cmd_uri(args: argparse.Namespace) -> int:
    try:
        uri = build_payment_uri(args.to, args.amount, comment=args.comment)
        output = format_payment_request(
            args.to, args.amount, comment=args.comment, show_qr=args.qr
        )
    except (ValidationError, ValueError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    if args.qr:
        print(output)
    else:
        # Keep non-QR output compact but include key details.
        print(output)
    return 0


def _cmd_convert(args: argparse.Namespace) -> int:
    try:
        result = usd_to_zano(
            args.usd,
            price_usd=args.price,
            fee_buffer_zano=args.fee_buffer,
        )
    except (ValueError, PriceFetchError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(format_conversion(result))
    if args.json:
        print("\nJSON:")
        print(json.dumps(result.to_dict(), indent=2))
    return 0


def _cmd_invoice(args: argparse.Namespace) -> int:
    try:
        invoice = generate_invoice(
            args.to,
            args.usd,
            order_id=args.order_id,
            comment=args.comment,
            price_usd=args.price,
            fee_buffer_zano=args.fee_buffer,
            ttl_minutes=args.ttl_minutes,
        )
    except (ValidationError, ValueError, PriceFetchError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(invoice_to_json(invoice))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="zano-toolkit",
        description="Zano Payment URI Toolkit - validate addresses, build payment URIs, convert USD to ZANO, and generate invoices.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_validate = sub.add_parser(
        "validate", help="Validate a Zano standard address, integrated address, or alias"
    )
    p_validate.add_argument("address_or_alias", help="Zano address (Zx.../iZ...) or alias (@name)")
    p_validate.set_defaults(func=_cmd_validate)

    p_uri = sub.add_parser("uri", help="Build a Zano payment URI")
    p_uri.add_argument("--to", required=True, help="Recipient address or alias")
    p_uri.add_argument("--amount", required=True, help="Amount in ZANO (e.g. 1.25)")
    p_uri.add_argument("--comment", help="Optional payment comment/memo")
    p_uri.add_argument("--qr", action="store_true", help="Show an ASCII QR code")
    p_uri.set_defaults(func=_cmd_uri)

    p_convert = sub.add_parser("convert", help="Convert a USD amount to ZANO using live price data")
    p_convert.add_argument("--usd", required=True, help="USD amount to convert")
    p_convert.add_argument(
        "--price",
        help="Manual ZANO/USD price (skips live fetch; useful for offline use)",
    )
    p_convert.add_argument(
        "--fee-buffer",
        default="0.11",
        help="Fee buffer in ZANO to add to total (default: 0.11)",
    )
    p_convert.add_argument("--json", action="store_true", help="Also print JSON result")
    p_convert.set_defaults(func=_cmd_convert)

    p_invoice = sub.add_parser("invoice", help="Generate a structured JSON merchant payment request")
    p_invoice.add_argument("--to", required=True, help="Recipient address or alias")
    p_invoice.add_argument("--usd", required=True, help="Invoice amount in USD")
    p_invoice.add_argument("--order-id", help="Merchant order/invoice reference")
    p_invoice.add_argument("--comment", help="Optional payment comment/memo")
    p_invoice.add_argument("--price", help="Manual ZANO/USD price (skips live fetch)")
    p_invoice.add_argument(
        "--fee-buffer",
        default="0.11",
        help="Fee buffer in ZANO to add to total (default: 0.11)",
    )
    p_invoice.add_argument(
        "--ttl-minutes",
        type=int,
        default=30,
        help="Invoice validity window in minutes (default: 30)",
    )
    p_invoice.set_defaults(func=_cmd_invoice)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
