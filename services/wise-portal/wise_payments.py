"""Wise send/receive form backends — authenticated proxy to KoreNet.API.

Every route forwards to the live ``api/wise/portal/*`` surface on
KoreNet.API via ``korenet_api_proxy.proxy_json`` (service-key + LICK
signed). The portal never invents provider data: upstream status codes and
payloads are relayed verbatim so the UI can render real provider state,
errors and disabled conditions.
"""

from __future__ import annotations

import sys
from typing import Any, Dict

from flask import jsonify, request

_shared = "shared"
import os

_cand = os.path.join(os.path.dirname(__file__), "shared")
if not os.path.isdir(_cand):
    _cand = os.path.join(os.path.dirname(__file__), "..", "shared")
if _cand not in sys.path:
    sys.path.insert(0, _cand)

from korenet_api_proxy import proxy_json  # noqa: E402

PREFIX = "/api/wise/portal"

# portal path suffix -> (method, upstream path template)
# Upstream paths mirror KoreNet.API WisePortalController exactly.


def _upstream(path: str) -> str:
    return f"{PREFIX}/{path}"


def register_wise_payments(app) -> None:
    """Register send/receive proxy routes on the Flask app."""

    # ── SEND ────────────────────────────────────────────────────────────

    @app.route(f"{PREFIX}/recipients")
    def _recipients_list():
        return proxy_json("GET", _upstream("recipients"))

    @app.route(f"{PREFIX}/recipients", methods=["POST"])
    def _recipients_create():
        return proxy_json(
            "POST", _upstream("recipients"), request.get_json(silent=True) or {}
        )

    @app.route(f"{PREFIX}/account-requirements")
    def _account_requirements():
        qs = request.query_string.decode("utf-8")
        path = _upstream("account-requirements") + (f"?{qs}" if qs else "")
        return proxy_json("GET", path)

    @app.route(f"{PREFIX}/quote", methods=["POST"])
    def _quote():
        return proxy_json(
            "POST", _upstream("quote"), request.get_json(silent=True) or {}
        )

    @app.route(f"{PREFIX}/transfer", methods=["POST"])
    def _transfer():
        return proxy_json(
            "POST", _upstream("transfer"), request.get_json(silent=True) or {}
        )

    @app.route(f"{PREFIX}/transfer-status/<transfer_id>")
    def _transfer_status(transfer_id: str):
        return proxy_json("GET", _upstream(f"transfer-status/{transfer_id}"))

    @app.route(f"{PREFIX}/balances")
    def _balances():
        return proxy_json("GET", _upstream("balances"))

    @app.route(f"{PREFIX}/funding-sources")
    def _funding_sources():
        return proxy_json("GET", _upstream("funding-sources"))

    # ── RECEIVE ─────────────────────────────────────────────────────────

    @app.route(f"{PREFIX}/receive/account-details")
    def _receive_account_details():
        return proxy_json("GET", _upstream("receive/account-details"))

    @app.route(f"{PREFIX}/receive/capabilities")
    def _receive_capabilities():
        return proxy_json("GET", _upstream("receive/capabilities"))

    @app.route(f"{PREFIX}/payments/status")
    def _payments_status():
        return proxy_json("GET", _upstream("health"))
