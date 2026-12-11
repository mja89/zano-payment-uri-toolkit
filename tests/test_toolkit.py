import json
import unittest
from datetime import datetime, timezone
from decimal import Decimal

from zano_toolkit.converter import format_conversion, usd_to_zano
from zano_toolkit.invoice import generate_invoice
from zano_toolkit.uri_builder import build_payment_uri, generate_qr_ascii
from zano_toolkit.validator import (
    ValidationError,
    is_valid_recipient,
    validate_alias,
    validate_integrated_address,
    validate_recipient,
    validate_standard_address,
)


VALID_STANDARD = "Zx" + "1" * 96  # valid format for pragmatic checks
VALID_INTEGRATED = "iZ" + "2" * 120
VALID_ALIAS = "@merchant.shop_1"


class TestValidator(unittest.TestCase):
    def test_validate_standard_address_ok(self):
        res = validate_standard_address(VALID_STANDARD)
        self.assertEqual(res.kind, "standard_address")
        self.assertEqual(res.normalized, VALID_STANDARD)

    def test_validate_standard_address_rejects_bad_prefix(self):
        with self.assertRaises(ValidationError):
            validate_standard_address("Tx" + "1" * 96)

    def test_validate_standard_address_rejects_bad_chars(self):
        with self.assertRaises(ValidationError):
            validate_standard_address("Zx" + "0" * 96)  # '0' not in base58

    def test_validate_standard_address_rejects_short(self):
        with self.assertRaises(ValidationError):
            validate_standard_address("Zx123")

    def test_validate_integrated_address_ok(self):
        res = validate_integrated_address(VALID_INTEGRATED)
        self.assertEqual(res.kind, "integrated_address")

    def test_validate_integrated_address_rejects_standard(self):
        with self.assertRaises(ValidationError):
            validate_integrated_address(VALID_STANDARD)

    def test_validate_alias_ok(self):
        res = validate_alias(VALID_ALIAS)
        self.assertEqual(res.kind, "alias")
        self.assertEqual(res.normalized, VALID_ALIAS)

    def test_validate_alias_rejects_uppercase(self):
        with self.assertRaises(ValidationError):
            validate_alias("@Merchant")

    def test_validate_alias_rejects_bad_start(self):
        with self.assertRaises(ValidationError):
            validate_alias("@-bad")

    def test_validate_alias_rejects_too_short(self):
        with self.assertRaises(ValidationError):
            validate_alias("@a")

    def test_validate_alias_rejects_consecutive_dots(self):
        with self.assertRaises(ValidationError):
            validate_alias("@bad..name")

    def test_validate_recipient_dispatch(self):
        self.assertEqual(validate_recipient(VALID_STANDARD).kind, "standard_address")
        self.assertEqual(validate_recipient(VALID_INTEGRATED).kind, "integrated_address")
        self.assertEqual(validate_recipient(VALID_ALIAS).kind, "alias")

    def test_validate_recipient_rejects_unknown(self):
        with self.assertRaises(ValidationError):
            validate_recipient("not-a-zano-id")

    def test_is_valid_recipient(self):
        self.assertTrue(is_valid_recipient(VALID_STANDARD))
        self.assertTrue(is_valid_recipient(VALID_ALIAS))
        self.assertFalse(is_valid_recipient(""))
        self.assertFalse(is_valid_recipient("hello"))


class TestUriBuilder(unittest.TestCase):
    def test_build_payment_uri_basic(self):
        uri = build_payment_uri(VALID_STANDARD, "1.25")
        self.assertEqual(
            uri,
            f"zano:{VALID_STANDARD}?amount=1.25",
        )

    def test_build_payment_uri_with_comment_encoding(self):
        uri = build_payment_uri(VALID_ALIAS, 2, comment="Order #42: coffee & cake")
        self.assertTrue(uri.startswith("zano:@merchant.shop_1?"))
        self.assertIn("amount=2", uri)
        self.assertIn("comment=Order%20%2342%3A%20coffee%20%26%20cake", uri)

    def test_build_payment_uri_rejects_invalid_recipient(self):
        with self.assertRaises(ValidationError):
            build_payment_uri("bad", 1)

    def test_build_payment_uri_rejects_bad_amount(self):
        with self.assertRaises(ValueError):
            build_payment_uri(VALID_STANDARD, 0)
        with self.assertRaises(ValueError):
            build_payment_uri(VALID_STANDARD, -1)
        with self.assertRaises(ValueError):
            build_payment_uri(VALID_STANDARD, "abc")

    def test_build_payment_uri_rejects_excess_precision(self):
        with self.assertRaises(ValueError):
            build_payment_uri(VALID_STANDARD, "1.1234567890123")

    def test_generate_qr_ascii_contains_blocks(self):
        uri = build_payment_uri(VALID_STANDARD, "1")
        qr = generate_qr_ascii(uri)
        self.assertIsInstance(qr, str)
        self.assertGreater(len(qr.splitlines()), 5)
        # should contain QR block characters
        self.assertTrue(any(ch in qr for ch in "█▀▄ "))


class TestConverter(unittest.TestCase):
    def test_usd_to_zano_manual_price(self):
        res = usd_to_zano("10.00", price_usd="2.50", fee_buffer_zano="0.11")
        self.assertEqual(res.usd_amount, Decimal("10.00"))
        self.assertEqual(res.zano_price_usd, Decimal("2.50"))
        self.assertEqual(res.zano_amount, Decimal("4"))
        self.assertEqual(res.fee_buffer_zano, Decimal("0.11"))
        self.assertEqual(res.total_zano, Decimal("4.11"))
        self.assertEqual(res.source, "manual")

    def test_usd_to_zano_rounds_up(self):
        # 1 / 3 = 0.333... should round up at 12 decimals
        res = usd_to_zano("1", price_usd="3", fee_buffer_zano="0")
        self.assertEqual(res.zano_amount, Decimal("0.333333333334"))
        self.assertEqual(res.total_zano, Decimal("0.333333333334"))

    def test_usd_to_zano_rejects_invalid(self):
        with self.assertRaises(ValueError):
            usd_to_zano("0", price_usd="2")
        with self.assertRaises(ValueError):
            usd_to_zano("10", price_usd="0")
        with self.assertRaises(ValueError):
            usd_to_zano("-5", price_usd="2")

    def test_format_conversion(self):
        res = usd_to_zano("5", price_usd="1.25", fee_buffer_zano="0.11")
        text = format_conversion(res)
        self.assertIn("USD amount:", text)
        self.assertIn("Total to send:", text)
        self.assertIn("4.11", text)


class TestInvoice(unittest.TestCase):
    def test_generate_invoice_structure(self):
        created = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        inv = generate_invoice(
            VALID_ALIAS,
            "25.00",
            order_id="ORDER-123",
            comment="Test order",
            price_usd="2.50",
            fee_buffer_zano="0.11",
            ttl_minutes=15,
            invoice_id="inv_test123",
            created_at=created,
        )
        self.assertEqual(inv["version"], "1.0")
        self.assertEqual(inv["invoice_id"], "inv_test123")
        self.assertEqual(inv["order_id"], "ORDER-123")
        self.assertEqual(inv["status"], "pending")
        self.assertEqual(inv["created_at"], "2026-01-01T12:00:00Z")
        self.assertEqual(inv["expires_at"], "2026-01-01T12:15:00Z")
        self.assertEqual(inv["recipient"]["kind"], "alias")
        self.assertEqual(inv["recipient"]["value"], VALID_ALIAS)
        self.assertEqual(inv["amounts"]["usd"], "25.00")
        self.assertEqual(inv["amounts"]["zano"], "10")
        self.assertEqual(inv["amounts"]["total_zano"], "10.11")
        self.assertEqual(inv["amounts"]["price_source"], "manual")
        self.assertIn("zano:@merchant.shop_1?", inv["payment_uri"])
        self.assertIn("amount=10.11", inv["payment_uri"])
        self.assertIn("comment=Test%20order", inv["payment_uri"])
        self.assertIn("instructions", inv["verification"])
        self.assertTrue(len(inv["verification"]["instructions"]) >= 3)

    def test_generate_invoice_json_serializable(self):
        inv = generate_invoice(VALID_STANDARD, "5", price_usd="1", ttl_minutes=10)
        payload = json.dumps(inv)
        parsed = json.loads(payload)
        self.assertEqual(parsed["recipient"]["kind"], "standard_address")
        self.assertIn("payment_uri", parsed)

    def test_generate_invoice_rejects_bad_ttl(self):
        with self.assertRaises(ValueError):
            generate_invoice(VALID_STANDARD, "5", price_usd="1", ttl_minutes=0)

    def test_generate_invoice_rejects_bad_recipient(self):
        with self.assertRaises(ValidationError):
            generate_invoice("nope", "5", price_usd="1")


if __name__ == "__main__":
    unittest.main()
