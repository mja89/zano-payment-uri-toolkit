"""Zano payment URI builder and QR code helpers."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Optional
from urllib.parse import quote, urlencode

from .validator import validate_recipient

ZANO_SCHEME = "zano"


def _normalize_amount(amount: float | int | str | Decimal) -> str:
    """Normalize a ZANO amount to a plain decimal string.

    - Rejects non-positive or non-numeric values
    - Preserves precision without scientific notation
    - Strips trailing zeros for cleaner URIs
    """
    try:
        dec = Decimal(str(amount))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError(f"Invalid amount: {amount!r}") from exc
    if not dec.is_finite() or dec <= 0:
        raise ValueError("Amount must be a positive number")
    # Quantize to Zano's 12 decimal max precision (atomic units) while allowing
    # smaller precision inputs; reject over-precision.
    max_decimals = 12
    if -dec.as_tuple().exponent > max_decimals:
        raise ValueError("Amount has more than 12 decimal places")
    normalized = format(dec.normalize(), "f")
    if "." in normalized:
        normalized = normalized.rstrip("0").rstrip(".")
    return normalized


def build_payment_uri(
    recipient: str,
    amount: float | int | str | Decimal,
    comment: Optional[str] = None,
) -> str:
    """Build a Zano payment URI.

    Format: zano:<recipient>?amount=<amount>&comment=<encoded_comment>
    The recipient is validated before building the URI.
    """
    validated = validate_recipient(recipient)
    amount_str = _normalize_amount(amount)

    params: list[tuple[str, str]] = [("amount", amount_str)]
    if comment:
        if not isinstance(comment, str):
            raise ValueError("Comment must be a string")
        params.append(("comment", comment))

    query = urlencode(params, quote_via=quote, safe="")
    return f"{ZANO_SCHEME}:{validated.normalized}?{query}"


def generate_qr_ascii(uri: str) -> str:
    """Render a QR code as ASCII/terminal-friendly text.

    Uses the `qrcode` library. The output is suitable for printing in a terminal
    or embedding in plain-text docs.
    """
    try:
        import qrcode  # type: ignore
    except ImportError as exc:  # pragma: no cover - exercised via dependency check
        raise RuntimeError(
            "The 'qrcode' package is required for QR generation. "
            "Install dependencies with: pip install -r requirements.txt"
        ) from exc

    qr = qrcode.QRCode(border=1, error_correction=qrcode.constants.ERROR_CORRECT_M)
    qr.add_data(uri)
    qr.make(fit=True)
    matrix = qr.get_matrix()

    # Render using compact Unicode half blocks for a scannable, compact display.
    # Two QR rows per terminal row: top = upper half block, bottom = lower.
    black = "█"
    white = " "
    upper = "▀"
    lower = "▄"
    full = "█"
    empty = " "

    lines: list[str] = []
    # Pad to even number of rows
    rows = list(matrix)
    if len(rows) % 2 == 1:
        rows.append([False] * len(rows[0]))

    for i in range(0, len(rows), 2):
        top_row = rows[i]
        bot_row = rows[i + 1]
        line_chars = []
        for top, bot in zip(top_row, bot_row):
            if top and bot:
                line_chars.append(full)
            elif top and not bot:
                line_chars.append(upper)
            elif not top and bot:
                line_chars.append(lower)
            else:
                line_chars.append(empty)
        lines.append("".join(line_chars))
    return "\n".join(lines)


def format_payment_request(
    recipient: str,
    amount: float | int | str | Decimal,
    comment: Optional[str] = None,
    show_qr: bool = False,
) -> str:
    """Return a human-readable payment request block (optionally with QR)."""
    uri = build_payment_uri(recipient, amount, comment)
    validated = validate_recipient(recipient)
    amount_str = _normalize_amount(amount)
    parts = [
        "Zano Payment Request",
        f"  Recipient: {validated.normalized} ({validated.kind})",
        f"  Amount:    {amount_str} ZANO",
    ]
    if comment:
        parts.append(f"  Comment:   {comment}")
    parts.append(f"  URI:       {uri}")
    if show_qr:
        parts.append("")
        parts.append("Scan QR (terminal):")
        parts.append(generate_qr_ascii(uri))
    return "\n".join(parts)
