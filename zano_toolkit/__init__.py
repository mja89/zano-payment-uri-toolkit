"""Zano Payment URI Toolkit.

A lightweight Python toolkit for validating Zano recipients, building payment URIs,
converting USD amounts to ZANO, and generating merchant invoices.
"""

from .converter import ConversionResult, PriceFetchError, fetch_zano_price, usd_to_zano
from .invoice import generate_invoice, invoice_to_json
from .uri_builder import build_payment_uri, generate_qr_ascii
from .validator import (
    ValidationError,
    ValidationResult,
    is_valid_recipient,
    validate_alias,
    validate_integrated_address,
    validate_recipient,
    validate_standard_address,
)

__all__ = [
    "ConversionResult",
    "PriceFetchError",
    "ValidationError",
    "ValidationResult",
    "build_payment_uri",
    "fetch_zano_price",
    "generate_invoice",
    "generate_qr_ascii",
    "invoice_to_json",
    "is_valid_recipient",
    "usd_to_zano",
    "validate_alias",
    "validate_integrated_address",
    "validate_recipient",
    "validate_standard_address",
]

__version__ = "0.1.0"
