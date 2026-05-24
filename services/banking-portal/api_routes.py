"""KoreNet API paths used by banking-portal (relative to KORENET_API_URL)."""

from urllib.parse import quote


def accounts(email: str) -> str:
    return f"/banking/accounts/{quote(email, safe='')}"


def transactions(email: str) -> str:
    return f"/banking/transactions/{quote(email, safe='')}"


def cards(email: str) -> str:
    return f"/banking/cards/{quote(email, safe='')}"


PAYMENT_RAILS = "/payment-rails"
CURRENCIES = "/currencies"
FX_RATES = "/fx/rates"
FX_CONVERT = "/fx/convert"
TRANSFERS = "/banking/transfers"
