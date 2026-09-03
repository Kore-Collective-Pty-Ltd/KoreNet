"""KoreNet API paths used by banking-portal (relative to KORENET_API_URL)."""


def accounts_path(email: str) -> str:
    return "/api/banking/accounts"


def accounts_params(email: str) -> dict:
    return {"email": email}


def transactions_path(email: str) -> str:
    return "/api/banking/transactions"


def transactions_params(email: str, *, limit: int | None = None) -> dict:
    params: dict = {"email": email}
    if limit is not None:
        params["limit"] = limit
    return params


def cards_path(email: str) -> str:
    return "/api/banking/cards"


def cards_params(email: str) -> dict:
    return {"email": email}


# BFF paths on bank-api / korenet-api (avoid /api/korepayx/* — conflicts with KorePayXController).
PAYMENT_RAILS = "/api/payment-rails"
CURRENCIES = "/api/currencies"
# Use banking BFF paths — /api/fx/rates conflicts with FXController + catch-all routing.
FX_RATES = "/api/banking/fx/rates"
FX_CONVERT = "/api/banking/fx/convert"
TRANSFERS = "/api/banking/transfers"
PIPELINE_PROJECT = "/api/v1/pipeline-project"
PAYROLL_READINESS = "/api/korenet/orchestrator/kcm1-go-live/health"
