"""Fiat/USD to ZANO conversion utilities with live price lookup."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_UP
from typing import Any, Optional

import requests

COINGECKO_SIMPLE_PRICE_URL = "https://api.coingecko.com/api/v3/simple/price"
DEFAULT_COIN_ID = "zano"
DEFAULT_VS_CURRENCY = "usd"
DEFAULT_TIMEOUT_SECONDS = 10
# Conservative default buffer covering typical network/alias-related fees.
DEFAULT_FEE_BUFFER_ZANO = Decimal("0.11")
ZANO_DECIMALS = 12


class PriceFetchError(RuntimeError):
    """Raised when a live price cannot be fetched."""


@dataclass(frozen=True)
class PriceQuote:
    coin_id: str
    vs_currency: str
    price: Decimal
    source: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "coin_id": self.coin_id,
            "vs_currency": self.vs_currency,
            "price": str(self.price),
            "source": self.source,
        }


@dataclass(frozen=True)
class ConversionResult:
    usd_amount: Decimal
    zano_price_usd: Decimal
    zano_amount: Decimal
    fee_buffer_zano: Decimal
    total_zano: Decimal
    source: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "usd_amount": str(self.usd_amount),
            "zano_price_usd": str(self.zano_price_usd),
            "zano_amount": str(self.zano_amount),
            "fee_buffer_zano": str(self.fee_buffer_zano),
            "total_zano": str(self.total_zano),
            "source": self.source,
        }


def _to_decimal(value: Any, *, name: str) -> Decimal:
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError(f"Invalid {name}: {value!r}") from exc
    if not dec.is_finite():
        raise ValueError(f"Invalid {name}: {value!r}")
    return dec


def fetch_zano_price(
    *,
    coin_id: str = DEFAULT_COIN_ID,
    vs_currency: str = DEFAULT_VS_CURRENCY,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
    session: Optional[requests.Session] = None,
    url: str = COINGECKO_SIMPLE_PRICE_URL,
) -> PriceQuote:
    """Fetch the live ZANO price from CoinGecko's simple price API.

    Raises PriceFetchError with a clear message on network/response issues.
    """
    params = {"ids": coin_id, "vs_currencies": vs_currency}
    http = session or requests
    try:
        resp = http.get(url, params=params, timeout=timeout)
    except requests.RequestException as exc:
        raise PriceFetchError(
            f"Unable to fetch ZANO price (network error): {exc}. "
            "Check your connection or provide a manual price."
        ) from exc

    try:
        resp.raise_for_status()
    except requests.HTTPError as exc:
        raise PriceFetchError(
            f"Price API returned HTTP {resp.status_code}: {resp.text[:200]}"
        ) from exc

    try:
        data = resp.json()
    except ValueError as exc:
        raise PriceFetchError("Price API returned invalid JSON") from exc

    try:
        price_raw = data[coin_id][vs_currency]
    except (KeyError, TypeError) as exc:
        raise PriceFetchError(
            f"Price API response missing '{coin_id}.{vs_currency}' field: {data!r}"
        ) from exc

    price = _to_decimal(price_raw, name="price")
    if price <= 0:
        raise PriceFetchError(f"Price API returned non-positive price: {price_raw!r}")

    return PriceQuote(coin_id=coin_id, vs_currency=vs_currency, price=price, source=url)


def usd_to_zano(
    usd_amount: float | int | str | Decimal,
    *,
    price_usd: Optional[float | int | str | Decimal] = None,
    fee_buffer_zano: float | int | str | Decimal = DEFAULT_FEE_BUFFER_ZANO,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
    session: Optional[requests.Session] = None,
) -> ConversionResult:
    """Convert a USD amount to ZANO.

    If `price_usd` is provided, it is used directly (offline-friendly). Otherwise
    the live price is fetched from CoinGecko.

    The result includes a fee buffer (default 0.11 ZANO) to help cover standard
    network/alias fees.
    """
    usd = _to_decimal(usd_amount, name="USD amount")
    if usd <= 0:
        raise ValueError("USD amount must be greater than zero")

    fee = _to_decimal(fee_buffer_zano, name="fee buffer")
    if fee < 0:
        raise ValueError("Fee buffer cannot be negative")

    if price_usd is not None:
        price = _to_decimal(price_usd, name="price")
        if price <= 0:
            raise ValueError("Price must be greater than zero")
        source = "manual"
    else:
        quote = fetch_zano_price(timeout=timeout, session=session)
        price = quote.price
        source = quote.source

    # Round UP so the merchant receives at least the requested USD value.
    quantum = Decimal("1").scaleb(-ZANO_DECIMALS)  # 10^-12
    zano_amount = (usd / price).quantize(quantum, rounding=ROUND_UP).normalize()
    total = (zano_amount + fee).quantize(quantum, rounding=ROUND_UP).normalize()
    # Decimal.normalize() can produce scientific notation (e.g. 1E+1); format as plain.
    zano_amount = Decimal(format(zano_amount, "f"))
    total = Decimal(format(total, "f"))
    # Strip trailing zeros for clean display but keep at least integer part.
    def _clean(d: Decimal) -> Decimal:
        s = format(d, "f")
        if "." in s:
            s = s.rstrip("0").rstrip(".")
        return Decimal(s)
    zano_amount = _clean(zano_amount)
    total = _clean(total)
    fee = _clean(Decimal(format(fee.normalize(), "f")))

    return ConversionResult(
        usd_amount=usd,
        zano_price_usd=price,
        zano_amount=zano_amount,
        fee_buffer_zano=fee,
        total_zano=total,
        source=source,
    )


def format_conversion(result: ConversionResult) -> str:
    """Format a conversion result for human-readable CLI output."""
    return "\n".join(
        [
            "ZANO Conversion",
            f"  USD amount:      ${result.usd_amount}",
            f"  ZANO price:      ${result.zano_price_usd} (source: {result.source})",
            f"  ZANO amount:     {result.zano_amount} ZANO",
            f"  Fee buffer:      {result.fee_buffer_zano} ZANO",
            f"  Total to send:   {result.total_zano} ZANO",
        ]
    )
