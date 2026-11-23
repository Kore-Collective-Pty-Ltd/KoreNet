#!/usr/bin/env python3
"""
MorrisonBank — Neobank service for ``morrisonbank.korenet.cloud``
================================================================

A complete, self-contained consumer neobank built on the KoreNet sovereign
stack conventions:

  * Structured JSON logging with a correlation id on every request.
  * Fail-fast startup config validation (with safe dev defaults for local runs).
  * JWT (HS256) session auth via httpOnly cookie + Bearer header for the API.
  * Double-entry ledger (see ``bank_core.Bank``) — the ledger always balances.
  * Hardened response headers (CSP, HSTS, frame options, etc.).

Surfaces:
  * Server-rendered customer UI under ``/app/*`` (dashboard, accounts, cards,
    move money, payees, transactions).
  * JSON REST API under ``/api/v1/*``.
  * ``/health`` and ``/health/ready`` shared-core health contract endpoints.

No real external money movement is performed; outbound payments settle against
the internal treasury and are explicitly simulated.
"""

from __future__ import annotations

import json
import logging
import os
import time
import uuid
from datetime import datetime, timedelta, timezone
from functools import wraps
from typing import Any, Callable

import bank_core as core
import jwt as pyjwt
import ui
from flask import (
    Flask,
    g,
    jsonify,
    make_response,
    redirect,
    render_template_string,
    request,
)
from flask_cors import CORS

# ?????????????????????????????????????????????????????????????????????????????
# Structured JSON logging
# ?????????????????????????????????????????????????????????????????????????????


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "service": "morrisonbank",
            "message": record.getMessage(),
        }
        extra = getattr(record, "ctx", {})
        if extra:
            payload.update(extra)
        return json.dumps(payload, default=str)


_handler = logging.StreamHandler()
_handler.setFormatter(_JsonFormatter())
logger = logging.getLogger("morrisonbank")
logger.setLevel(logging.INFO)
logger.addHandler(_handler)
logger.propagate = False


def slog(level: str, msg: str, **ctx: Any) -> None:
    rec = logging.LogRecord(
        "morrisonbank",
        getattr(logging, level.upper(), logging.INFO),
        "",
        0,
        msg,
        (),
        None,
    )
    rec.ctx = ctx  # type: ignore[attr-defined]
    logger.handle(rec)


# ?????????????????????????????????????????????????????????????????????????????
# Config
# ?????????????????????????????????????????????????????????????????????????????

JWT_SECRET = os.getenv("MORRISONBANK_JWT_SECRET", os.getenv("KORENET_JWT_SECRET", ""))
ENV = os.getenv("MORRISONBANK_ENV", os.getenv("KORENET_ENV", "development")).lower()
JWT_ISSUER = os.getenv("JWT_ISSUER", "morrisonbank.korenet.cloud")
JWT_AUDIENCE = os.getenv("JWT_AUDIENCE", "morrisonbank.korenet.cloud")
COOKIE_SECURE = os.getenv("MORRISONBANK_COOKIE_SECURE", "1") not in {
    "0",
    "false",
    "False",
}
TOKEN_TTL_HOURS = int(os.getenv("MORRISONBANK_TOKEN_TTL_HOURS", "12"))


def _validate_startup_config() -> None:
    global JWT_SECRET
    if not JWT_SECRET:
        if ENV in {"development", "dev", "test", "local"}:
            JWT_SECRET = "morrisonbank-dev-secret-change-me"
            slog(
                "warning",
                "jwt_secret_default",
                detail="Using insecure dev JWT secret; set MORRISONBANK_JWT_SECRET in production",
            )
        else:
            raise RuntimeError(
                "[morrisonbank] Refusing to start: MORRISONBANK_JWT_SECRET is required in "
                f"env '{ENV}'."
            )
    slog("info", "startup_config_ok", env=ENV, cookie_secure=COOKIE_SECURE)


_validate_startup_config()

bank = core.Bank()

app = Flask(__name__)
import os as _os_ae
import sys as _sys_ae
_shared_ae = _os_ae.path.join(_os_ae.path.dirname(__file__), "..", "shared")
if _shared_ae not in _sys_ae.path:
    _sys_ae.path.insert(0, _shared_ae)
import truth_panel  # noqa: E402

# ─────────────── Apex Elite Master Control Plane ────────────────────────────
try:
    from apex_elite_control_plane import register_apex_elite  # noqa: E402
    _apex_cp = register_apex_elite(app, "morrisonbank")
except Exception:  # pragma: no cover
    pass
CORS(
    app,
    resources={
        r"/api/*": {
            "origins": [
                "https://morrisonbank.korenet.cloud",
                "https://api.korenet.cloud",
            ]
        }
    },
)


# ?????????????????????????????????????????????????????????????????????????????
# JWT helpers
# ?????????????????????????????????????????????????????????????????????????????


def generate_token(customer: core.Customer) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": customer.id,
        "email": customer.email,
        "name": customer.full_name,
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "iat": now,
        "exp": now + timedelta(hours=TOKEN_TTL_HOURS),
        "jti": str(uuid.uuid4()),
    }
    return pyjwt.encode(payload, JWT_SECRET, algorithm="HS256")


def validate_token(token: str) -> dict | None:
    try:
        return pyjwt.decode(
            token,
            JWT_SECRET,
            algorithms=["HS256"],
            audience=JWT_AUDIENCE,
            issuer=JWT_ISSUER,
        )
    except pyjwt.InvalidTokenError as exc:
        slog("warning", "jwt_invalid", error=str(exc))
        return None


def _extract_token() -> str:
    token = request.cookies.get("mb_token", "")
    if not token:
        auth = request.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            token = auth[7:]
    return token


def require_auth(api: bool) -> Callable:
    def deco(f: Callable) -> Callable:
        @wraps(f)
        def wrapper(*args: Any, **kwargs: Any):
            cid = g.get("correlation_id", "")
            token = _extract_token()
            payload = validate_token(token) if token else None
            if not payload:
                if api:
                    return (
                        jsonify(
                            {"error": "authentication required", "correlation_id": cid}
                        ),
                        401,
                    )
                return redirect("/login")
            try:
                customer = bank.get_customer(payload["sub"])
            except core.NotFound:
                if api:
                    return (
                        jsonify({"error": "customer not found", "correlation_id": cid}),
                        401,
                    )
                return redirect("/login")
            request.customer = customer  # type: ignore[attr-defined]
            return f(*args, **kwargs)

        return wrapper

    return deco


api_auth = require_auth(api=True)
page_auth = require_auth(api=False)


# ?????????????????????????????????????????????????????????????????????????????
# Request lifecycle + error handling
# ?????????????????????????????????????????????????????????????????????????????


@app.before_request
def _before() -> None:
    g.correlation_id = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())
    g.start = time.monotonic()


@app.after_request
def _after(resp):  # type: ignore[no-untyped-def]
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self' 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
        "connect-src 'self'; frame-ancestors 'none';"
    )
    resp.headers["Strict-Transport-Security"] = (
        "max-age=63072000; includeSubDomains; preload"
    )
    resp.headers["X-Correlation-ID"] = g.get("correlation_id", "")
    if not request.path.startswith("/health"):
        slog(
            "info",
            "request",
            method=request.method,
            path=request.path,
            status=resp.status_code,
            elapsed_ms=int(
                (time.monotonic() - g.get("start", time.monotonic())) * 1000
            ),
            correlation_id=g.get("correlation_id", ""),
        )
    return resp


@app.errorhandler(core.BankError)
def _bank_error(exc: core.BankError):  # type: ignore[no-untyped-def]
    cid = g.get("correlation_id", "")
    slog(
        "warning",
        "bank_error",
        error=exc.message,
        status=exc.status_code,
        correlation_id=cid,
    )
    return jsonify({"error": exc.message, "correlation_id": cid}), exc.status_code


# ?????????????????????????????????????????????????????????????????????????????
# Helpers
# ?????????????????????????????????????????????????????????????????????????????


def _body() -> dict:
    return request.get_json(silent=True) or {}


def _set_session(customer: core.Customer):  # type: ignore[no-untyped-def]
    resp = make_response(redirect("/app"))
    resp.set_cookie(
        "mb_token",
        generate_token(customer),
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="Lax",
        max_age=TOKEN_TTL_HOURS * 3600,
    )
    return resp


# ?????????????????????????????????????????????????????????????????????????????
# Auth / landing routes
# ?????????????????????????????????????????????????????????????????????????????


@app.route("/")
def root():
    if validate_token(_extract_token()):
        return redirect("/app")
    return redirect("/login")


@app.route("/login", methods=["GET"])
def login_page():
    return render_template_string(
        ui.LANDING,
        mode="login",
        error=request.args.get("error"),
        form={},
        currencies=list(core.SUPPORTED_CURRENCIES),
    )


@app.route("/register", methods=["GET"])
def register_page():
    return render_template_string(
        ui.LANDING,
        mode="register",
        error=None,
        form={},
        currencies=list(core.SUPPORTED_CURRENCIES),
    )


@app.route("/login", methods=["POST"])
def login_submit():
    form = request.form
    try:
        customer = bank.authenticate(form.get("email", ""), form.get("password", ""))
    except core.BankError as exc:
        return render_template_string(
            ui.LANDING,
            mode="login",
            error=exc.message,
            form=dict(form),
            currencies=list(core.SUPPORTED_CURRENCIES),
        )
    slog(
        "info",
        "login_ok",
        customer_id=customer.id,
        correlation_id=g.get("correlation_id", ""),
    )
    return _set_session(customer)


@app.route("/register", methods=["POST"])
def register_submit():
    form = request.form
    try:
        result = bank.register_customer(
            email=form.get("email", ""),
            password=form.get("password", ""),
            full_name=form.get("full_name", ""),
            phone=form.get("phone", ""),
            currency=form.get("currency", core.DEFAULT_CURRENCY),
        )
    except core.BankError as exc:
        return render_template_string(
            ui.LANDING,
            mode="register",
            error=exc.message,
            form=dict(form),
            currencies=list(core.SUPPORTED_CURRENCIES),
        )
    customer = bank.get_customer(result["customer"]["id"])
    slog(
        "info",
        "register_ok",
        customer_id=customer.id,
        correlation_id=g.get("correlation_id", ""),
    )
    return _set_session(customer)


@app.route("/logout")
def logout():
    resp = make_response(redirect("/login"))
    resp.delete_cookie("mb_token")
    return resp


# ?????????????????????????????????????????????????????????????????????????????
# UI page routes
# ?????????????????????????????????????????????????????????????????????????????


@app.route("/app")
@page_auth
def page_dashboard():
    c = request.customer
    return render_template_string(
        ui.DASHBOARD,
        title="Dashboard",
        active="dashboard",
        customer=c.public(),
        accounts=[a.public() for a in bank.list_accounts(c.id)],
        cards=[card.public() for card in bank.list_cards(c.id)],
        transactions=[t.public() for t in bank.list_transactions(c.id, limit=6)],
        networth=bank.net_worth(c.id),
    )


@app.route("/app/accounts")
@page_auth
def page_accounts():
    c = request.customer
    return render_template_string(
        ui.ACCOUNTS,
        title="Accounts",
        active="accounts",
        customer=c.public(),
        accounts=[a.public() for a in bank.list_accounts(c.id)],
        currencies=list(core.SUPPORTED_CURRENCIES),
    )


@app.route("/app/cards")
@page_auth
def page_cards():
    c = request.customer
    return render_template_string(
        ui.CARDS,
        title="Cards",
        active="cards",
        customer=c.public(),
        cards=[card.public() for card in bank.list_cards(c.id)],
        accounts=[a.public() for a in bank.list_accounts(c.id)],
    )


@app.route("/app/move")
@page_auth
def page_move():
    c = request.customer
    return render_template_string(
        ui.MOVE,
        title="Move money",
        active="move",
        customer=c.public(),
        accounts=[a.public() for a in bank.list_accounts(c.id)],
        payees=[p.public() for p in bank.list_payees(c.id)],
    )


@app.route("/app/payees")
@page_auth
def page_payees():
    c = request.customer
    return render_template_string(
        ui.PAYEES,
        title="Payees",
        active="payees",
        customer=c.public(),
        payees=[p.public() for p in bank.list_payees(c.id)],
        currencies=list(core.SUPPORTED_CURRENCIES),
    )


@app.route("/app/transactions")
@page_auth
def page_transactions():
    c = request.customer
    return render_template_string(
        ui.TRANSACTIONS,
        title="Transactions",
        active="transactions",
        customer=c.public(),
        transactions=[t.public() for t in bank.list_transactions(c.id, limit=200)],
    )


# ?????????????????????????????????????????????????????????????????????????????
# JSON REST API
# ?????????????????????????????????????????????????????????????????????????????


@app.route("/api/v1/auth/register", methods=["POST"])
def api_register():
    b = _body()
    result = bank.register_customer(
        email=b.get("email", ""),
        password=b.get("password", ""),
        full_name=b.get("full_name", ""),
        phone=b.get("phone", ""),
        currency=b.get("currency", core.DEFAULT_CURRENCY),
    )
    customer = bank.get_customer(result["customer"]["id"])
    result["access_token"] = generate_token(customer)
    return jsonify(result), 201


@app.route("/api/v1/auth/login", methods=["POST"])
def api_login():
    b = _body()
    customer = bank.authenticate(b.get("email", ""), b.get("password", ""))
    return jsonify(
        {"access_token": generate_token(customer), "customer": customer.public()}
    )


@app.route("/api/v1/me", methods=["GET"])
@api_auth
def api_me():
    c = request.customer
    return jsonify(
        {
            "customer": c.public(),
            "accounts": [a.public() for a in bank.list_accounts(c.id)],
            "cards": [card.public() for card in bank.list_cards(c.id)],
            "net_worth": bank.net_worth(c.id),
        }
    )


@app.route("/api/v1/accounts", methods=["GET"])
@api_auth
def api_list_accounts():
    c = request.customer
    return jsonify({"accounts": [a.public() for a in bank.list_accounts(c.id)]})


@app.route("/api/v1/accounts", methods=["POST"])
@api_auth
def api_open_account():
    c = request.customer
    b = _body()
    acc = bank.open_account(
        c.id,
        b.get("name", ""),
        b.get("type", "current"),
        b.get("currency", core.DEFAULT_CURRENCY),
    )
    return jsonify({"account": acc.public()}), 201


@app.route("/api/v1/accounts/<account_id>", methods=["GET"])
@api_auth
def api_get_account(account_id: str):
    c = request.customer
    return jsonify({"account": bank.get_account(account_id, c.id).public()})


@app.route("/api/v1/accounts/<account_id>", methods=["PATCH"])
@api_auth
def api_patch_account(account_id: str):
    c = request.customer
    acc = bank.set_account_status(c.id, account_id, _body().get("status", ""))
    return jsonify({"account": acc.public()})


@app.route("/api/v1/cards", methods=["GET"])
@api_auth
def api_list_cards():
    c = request.customer
    return jsonify({"cards": [card.public() for card in bank.list_cards(c.id)]})


@app.route("/api/v1/cards", methods=["POST"])
@api_auth
def api_issue_card():
    c = request.customer
    b = _body()
    card = bank.issue_card(c.id, b.get("account_id", ""), b.get("type", "virtual"))
    return jsonify({"card": card.public()}), 201


@app.route("/api/v1/cards/<card_id>", methods=["PATCH"])
@api_auth
def api_patch_card(card_id: str):
    c = request.customer
    card = bank.set_card_status(c.id, card_id, _body().get("status", ""))
    return jsonify({"card": card.public()})


@app.route("/api/v1/cards/<card_id>/spend", methods=["POST"])
@api_auth
def api_card_spend(card_id: str):
    c = request.customer
    b = _body()
    return (
        jsonify(
            bank.card_spend(
                c.id,
                card_id,
                b.get("amount"),
                b.get("merchant", "Merchant"),
                b.get("description", ""),
            )
        ),
        201,
    )


@app.route("/api/v1/payees", methods=["GET"])
@api_auth
def api_list_payees():
    c = request.customer
    return jsonify({"payees": [p.public() for p in bank.list_payees(c.id)]})


@app.route("/api/v1/payees", methods=["POST"])
@api_auth
def api_add_payee():
    c = request.customer
    b = _body()
    payee = bank.add_payee(
        c.id,
        b.get("name", ""),
        b.get("account_number", ""),
        b.get("bank_name", ""),
        b.get("branch_code", ""),
        b.get("currency", core.DEFAULT_CURRENCY),
        b.get("reference", ""),
    )
    return jsonify({"payee": payee.public()}), 201


@app.route("/api/v1/payees/<payee_id>", methods=["DELETE"])
@api_auth
def api_delete_payee(payee_id: str):
    c = request.customer
    bank.delete_payee(c.id, payee_id)
    return jsonify({"deleted": payee_id})


@app.route("/api/v1/deposits", methods=["POST"])
@api_auth
def api_deposit():
    c = request.customer
    b = _body()
    return (
        jsonify(
            bank.deposit(
                c.id,
                b.get("account_id", ""),
                b.get("amount"),
                b.get("description", "Deposit"),
            )
        ),
        201,
    )


@app.route("/api/v1/transfers", methods=["POST"])
@api_auth
def api_transfer():
    c = request.customer
    b = _body()
    return (
        jsonify(
            bank.transfer(
                c.id,
                b.get("from_account_id", ""),
                b.get("to_account_id", ""),
                b.get("amount"),
                b.get("description", "Transfer"),
            )
        ),
        201,
    )


@app.route("/api/v1/payments", methods=["POST"])
@api_auth
def api_payment():
    c = request.customer
    b = _body()
    return (
        jsonify(
            bank.pay_payee(
                c.id,
                b.get("from_account_id", ""),
                b.get("payee_id", ""),
                b.get("amount"),
                b.get("description", ""),
            )
        ),
        201,
    )


@app.route("/api/v1/transactions", methods=["GET"])
@api_auth
def api_transactions():
    c = request.customer
    return jsonify(
        {
            "transactions": [
                t.public()
                for t in bank.list_transactions(
                    c.id,
                    account_id=request.args.get("account_id"),
                    limit=int(request.args.get("limit", "100")),
                )
            ]
        }
    )


# ?????????????????????????????????????????????????????????????????????????????
# Health contract
# ?????????????????????????????????????????????????????????????????????????????


@app.route("/health")
@app.route("/health/live")
def health():
    return jsonify(truth_panel.process_health('morrisonbank')), 200


@app.route("/health/ready")
@app.route("/ready")
def ready():
    balanced = bank.ledger_is_balanced()
    return jsonify(
        {
            "status": "ready" if balanced else "degraded",
            "service": "morrisonbank",
            "ledger_balanced": balanced,
            "customers": len(bank.customers),
        }
    ), (200 if balanced else 503)


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8080"))
    app.run(host="0.0.0.0", port=port, debug=False)
