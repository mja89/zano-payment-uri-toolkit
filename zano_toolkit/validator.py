"""Validation utilities for Zano addresses and aliases."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

# Zano addresses are base58-encoded. For this toolkit we perform pragmatic
# format validation (prefix + charset + length range) without full cryptographic
# checksum verification, which keeps the library lightweight and dependency-free.
_BASE58_RE = re.compile(r"^[123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz]+$")
_ALIAS_RE = re.compile(r"^[a-z0-9._-]+$")

# Observed Zano address lengths vary by type/network parameters; these bounds
# cover common mainnet formats while rejecting obviously malformed inputs.
_STANDARD_MIN_LEN = 50
_STANDARD_MAX_LEN = 120
_INTEGRATED_MIN_LEN = 100
_INTEGRATED_MAX_LEN = 200

AliasMinLen = 2
AliasMaxLen = 32


class ValidationError(ValueError):
    """Raised when a Zano identifier is invalid."""


@dataclass(frozen=True)
class ValidationResult:
    kind: Literal["standard_address", "integrated_address", "alias"]
    value: str
    normalized: str

    def to_dict(self) -> dict[str, str]:
        return {"kind": self.kind, "value": self.value, "normalized": self.normalized}


def _validate_base58(value: str, *, prefix: str, min_len: int, max_len: int, kind: str) -> str:
    if not isinstance(value, str) or not value:
        raise ValidationError(f"{kind} must be a non-empty string")
    if not value.startswith(prefix):
        raise ValidationError(f"{kind} must start with '{prefix}'")
    if len(value) < min_len or len(value) > max_len:
        raise ValidationError(
            f"{kind} length must be between {min_len} and {max_len} characters"
        )
    if not _BASE58_RE.match(value):
        raise ValidationError(f"{kind} contains invalid characters (expected base58)")
    return value


def validate_standard_address(address: str) -> ValidationResult:
    """Validate a standard Zano address (Zx... prefix)."""
    normalized = _validate_base58(
        address.strip(),
        prefix="Zx",
        min_len=_STANDARD_MIN_LEN,
        max_len=_STANDARD_MAX_LEN,
        kind="Standard Zano address",
    )
    return ValidationResult(kind="standard_address", value=address, normalized=normalized)


def validate_integrated_address(address: str) -> ValidationResult:
    """Validate an integrated Zano address (iZ... prefix)."""
    normalized = _validate_base58(
        address.strip(),
        prefix="iZ",
        min_len=_INTEGRATED_MIN_LEN,
        max_len=_INTEGRATED_MAX_LEN,
        kind="Integrated Zano address",
    )
    return ValidationResult(kind="integrated_address", value=address, normalized=normalized)


def validate_alias(alias: str) -> ValidationResult:
    """Validate a Zano alias in @username form.

    Rules:
    - Must start with '@'
    - Username is lowercase alphanumeric plus '.', '_', '-'
    - Username length is 2-32 characters
    - Cannot start or end with '.' or '-'
    """
    if not isinstance(alias, str) or not alias:
        raise ValidationError("Alias must be a non-empty string")
    raw = alias.strip()
    if not raw.startswith("@"):
        raise ValidationError("Alias must start with '@'")
    name = raw[1:]
    if len(name) < AliasMinLen or len(name) > AliasMaxLen:
        raise ValidationError(
            f"Alias name length must be between {AliasMinLen} and {AliasMaxLen} characters"
        )
    if not _ALIAS_RE.match(name):
        raise ValidationError(
            "Alias may contain only lowercase letters, numbers, dots, underscores, and hyphens"
        )
    if name[0] in ".-" or name[-1] in ".-":
        raise ValidationError("Alias cannot start or end with '.' or '-'")
    if ".." in name:
        raise ValidationError("Alias cannot contain consecutive dots")
    return ValidationResult(kind="alias", value=alias, normalized="@" + name)


def validate_recipient(value: str) -> ValidationResult:
    """Validate any supported Zano recipient (standard, integrated, or alias)."""
    if not isinstance(value, str) or not value.strip():
        raise ValidationError("Recipient must be a non-empty string")
    raw = value.strip()
    if raw.startswith("@"):
        return validate_alias(raw)
    if raw.startswith("iZ"):
        return validate_integrated_address(raw)
    if raw.startswith("Zx"):
        return validate_standard_address(raw)
    raise ValidationError(
        "Recipient must be a Zano address (Zx.../iZ...) or an alias (@name)"
    )


def is_valid_recipient(value: str) -> bool:
    """Return True when the value is a valid Zano recipient."""
    try:
        validate_recipient(value)
        return True
    except ValidationError:
        return False
