"""Structured merchant payment request (invoice) generation."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Optional

from .converter import DEFAULT_FEE_BUFFER_ZANO, usd_to_zano
from .uri_builder import build_payment_uri
from .validator import validate_recipient

INVOICE_VERSION = "1.0"


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _isoformat(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def generate_invoice(
    recipient: str,
    usd_amount: float | int | str | Decimal,
    *,
    order_id: Optional[str] = None,
    comment: Optional[str] = None,
    price_usd: Optional[float | int | str | Decimal] = None,
    fee_buffer_zano: float | int | str | Decimal = DEFAULT_FEE_BUFFER_ZANO,
    ttl_minutes: int = 30,
    invoice_id: Optional[str] = None,
    created_at: Optional[datetime] = None,
) -> dict[str, Any]:
    """Generate a structured JSON-serializable merchant payment request.

    The invoice includes a unique ID, validated recipient, USD/ZANO amounts,
    a Zano payment URI, expiration timestamp, and verification instructions.
    """
    if ttl_minutes <= 0:
        raise ValueError("ttl_minutes must be greater than zero")

    validated = validate_recipient(recipient)
    conversion = usd_to_zano(
        usd_amount,
        price_usd=price_usd,
        fee_buffer_zano=fee_buffer_zano,
    )

    created = created_at or _utc_now()
    expires = created + timedelta(minutes=ttl_minutes)
    inv_id = invoice_id or f"inv_{uuid.uuid4().hex[:16]}"

    # Use the total (amount + fee buffer) in the URI so the payer sends enough.
    uri = build_payment_uri(validated.normalized, conversion.total_zano, comment=comment)

    invoice: dict[str, Any] = {
        "version": INVOICE_VERSION,
        "invoice_id": inv_id,
        "order_id": order_id,
        "status": "pending",
        "created_at": _isoformat(created),
        "expires_at": _isoformat(expires),
        "recipient": {
            "value": validated.normalized,
            "kind": validated.kind,
        },
        "amounts": {
            "usd": str(conversion.usd_amount),
            "zano": str(conversion.zano_amount),
            "fee_buffer_zano": str(conversion.fee_buffer_zano),
            "total_zano": str(conversion.total_zano),
            "zano_price_usd": str(conversion.zano_price_usd),
            "price_source": conversion.source,
        },
        "payment_uri": uri,
        "comment": comment,
        "verification": {
            "method": "manual",
            "instructions": [
                "Open a Zano wallet and send the exact total_zano amount to the recipient.",
                "Use the payment URI or scan the QR code to pre-fill the transfer.",
                "After broadcast, confirm the transaction in your wallet history.",
                "For merchant-side reconciliation, match the invoice_id/order_id and verify the received amount and recipient.",
                "If using an alias, ensure it resolves to the expected address in the official Zano ecosystem before sending.",
            ],
            "notes": "This toolkit generates payment requests only; on-chain confirmation requires wallet/node integration.",
        },
    }
    return invoice


def invoice_to_json(invoice: dict[str, Any], *, indent: int = 2) -> str:
    """Serialize an invoice to JSON."""
    return json.dumps(invoice, indent=indent, ensure_ascii=False)
