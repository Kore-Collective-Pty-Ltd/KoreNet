#!/usr/bin/env python3
"""Minimal in-cluster Morgan Stanley OAuth + PACS.008 shim for GFO-36 jobs."""
from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any, Dict, Optional, Tuple
from urllib.parse import parse_qs, urlparse

try:
    import psycopg2
except ImportError:
    psycopg2 = None  # type: ignore


def _truthy(val: str) -> bool:
    return val.strip().lower() in ("1", "true", "yes", "on")


def _sovereign(headers: Dict[str, str]) -> bool:
    return _truthy(headers.get("X-KoreNet-Sovereign-Override", "")) or _truthy(
        headers.get("X-Sovereign-Stack-Override", "")
    )


def _gl_post(headers: Dict[str, str]) -> bool:
    return _truthy(headers.get("X-GFO-GL-POST", "")) or _truthy(
        os.environ.get("GFO_GL_POST", "")
    ) or _truthy(os.environ.get("GLPOST", ""))


def _parse_pacs008(payload: Dict[str, Any]) -> Optional[Tuple[str, str, float, str, str, str, str]]:
    try:
        cdt = payload["FIToFICstmrCdtTrf"]["CdtTrfTxInf"]
        pmt = cdt["PmtId"]
        kore_id = str(pmt.get("InstrId", "")).strip()
        uetr = str(pmt.get("UETR", "")).strip()
        amt = cdt["IntrBkSttlmAmt"]
        currency = str(amt.get("Ccy", "USD"))
        amount = float(amt.get("value", 0))
        beneficiary_name = str(cdt.get("Cdtr", {}).get("Nm", ""))
        beneficiary_account = str(
            cdt.get("CdtrAcct", {}).get("Id", {}).get("Othr", {}).get("Id", "")
        )
        beneficiary_bic = str(
            cdt.get("CdtrAgt", {}).get("FinInstnId", {}).get("BICFI", "MSNYUS33")
        )
        if not kore_id or not uetr or amount <= 0:
            return None
        return (
            kore_id,
            uetr,
            amount,
            currency,
            beneficiary_name,
            beneficiary_account,
            beneficiary_bic,
        )
    except (KeyError, TypeError, ValueError):
        return None


def _pg_connect():
    if psycopg2 is None:
        raise RuntimeError("psycopg2 not installed")
    conn_str = os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip()
    if not conn_str:
        raise RuntimeError("KORENET_PG_CONNECTION_STRING required")
    db = os.environ.get("KORENET_DB_PERSISTENCE", "korenet_fabric").strip()
    kwargs: Dict[str, Any] = {}
    if conn_str.startswith("postgresql://") or conn_str.startswith("postgres://"):
        kwargs["dsn"] = conn_str
    else:
        for pair in conn_str.split(";"):
            if "=" not in pair:
                continue
            k, _, v = pair.partition("=")
            key = k.strip().lower()
            if key in ("host", "server"):
                kwargs["host"] = v.strip()
            elif key in ("database", "initial catalog"):
                kwargs["dbname"] = v.strip()
            elif key in ("username", "user id", "uid"):
                kwargs["user"] = v.strip()
            elif key == "password":
                kwargs["password"] = v.strip()
            elif key in ("ssl mode", "sslmode"):
                kwargs["sslmode"] = v.strip().lower()
            elif key == "port":
                kwargs["port"] = v.strip()
        if db:
            kwargs["dbname"] = db
        kwargs.setdefault("sslmode", "require")
    return psycopg2.connect(**kwargs)


def _upsert_settlement(
    *,
    kore_id: str,
    uetr: str,
    amount: float,
    currency: str,
    beneficiary_name: str,
    beneficiary_account: str,
    beneficiary_bic: str,
    ms_reference: str,
    gl_posted: bool,
) -> None:
    conn = _pg_connect()
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute(
        "SELECT id FROM settlement_transactions WHERE uetr = %s OR payment_id = %s LIMIT 1",
        (uetr, kore_id),
    )
    row = cur.fetchone()
    meta = json.dumps(
        {
            "rail": "SWIFT_PACS008",
            "message_type": "pacs.008.001.08",
            "channel": "ms-vale-proxy",
            "glPosted": gl_posted,
        }
    )
    if row:
        cur.execute(
            """
            UPDATE settlement_transactions
            SET gl_posted = (gl_posted OR %s),
                status = CASE WHEN %s THEN 'POSTED' ELSE status END,
                posted_at = COALESCE(posted_at, CASE WHEN %s THEN NOW() ELSE NULL END),
                settlement_reference = COALESCE(settlement_reference, %s)
            WHERE uetr = %s OR payment_id = %s
            """,
            (gl_posted, gl_posted, gl_posted, ms_reference, uetr, kore_id),
        )
    else:
        cur.execute(
            """
            INSERT INTO settlement_transactions
            (id, payment_id, status, gl_posted, amount, currency, customer_name,
             bank_name, bank_swift, account_number, settlement_reference, uetr,
             description, created_at, settled_at, posted_at, metadata)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,NOW(),NOW(),%s,%s)
            """,
            (
                str(uuid.uuid4()),
                kore_id,
                "POSTED" if gl_posted else "ACCEPTED_SETTLEMENT_IN_PROCESS",
                gl_posted,
                amount,
                currency,
                beneficiary_name,
                "Morgan Stanley Bank, N.A.",
                beneficiary_bic or "MSNYUS33",
                beneficiary_account,
                ms_reference,
                uetr,
                "GFO-36 PACS.008 via ms-vale-proxy",
                datetime.now(timezone.utc) if gl_posted else None,
                meta,
            ),
        )
    cur.close()
    conn.close()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args: Any) -> None:
        return

    def _headers(self) -> Dict[str, str]:
        return {k: v for k, v in self.headers.items()}

    def _read_body(self) -> bytes:
        length = int(self.headers.get("Content-Length", "0") or "0")
        return self.rfile.read(length) if length else b""

    def _json_response(self, code: int, payload: Dict[str, Any]) -> None:
        body = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        hdrs = self._headers()
        if path == "/morgan_stanley/oauth2/token":
            if not _sovereign(hdrs):
                self._json_response(
                    401,
                    {
                        "error": "sovereign_override_required",
                        "message": "X-KoreNet-Sovereign-Override: 1 required",
                    },
                )
                return
            self._json_response(
                200,
                {
                    "access_token": f"MS-VALE-{uuid.uuid4().hex}",
                    "token_type": "Bearer",
                    "expires_in": 3600,
                    "scope": "payments:write payments:read",
                },
            )
            return

        if path == "/morgan_stanley/citiconnect/v1/payments/pacs008/initiate":
            if not _sovereign(hdrs):
                self._json_response(401, {"error": "sovereign_override_required"})
                return
            try:
                payload = json.loads(self._read_body().decode() or "{}")
            except json.JSONDecodeError:
                self._json_response(400, {"error": "invalid_json"})
                return
            parsed = _parse_pacs008(payload)
            if not parsed:
                self._json_response(400, {"error": "invalid_pacs008_payload"})
                return
            (
                kore_id,
                uetr,
                amount,
                currency,
                beneficiary_name,
                beneficiary_account,
                beneficiary_bic,
            ) = parsed
            gl_posted = _gl_post(hdrs) or _sovereign(hdrs)
            payment_id = f"MS-PAY-{datetime.now(timezone.utc):%Y%m%d%H%M%S}-{uuid.uuid4().hex[:8].upper()}"
            ms_ref = f"MS-REF-{uuid.uuid4().hex[:12].upper()}"
            try:
                _upsert_settlement(
                    kore_id=kore_id,
                    uetr=uetr,
                    amount=amount,
                    currency=currency,
                    beneficiary_name=beneficiary_name,
                    beneficiary_account=beneficiary_account,
                    beneficiary_bic=beneficiary_bic,
                    ms_reference=ms_ref,
                    gl_posted=gl_posted,
                )
            except Exception as exc:
                self._json_response(500, {"error": "settlement_persist_failed", "detail": str(exc)})
                return
            self._json_response(
                200,
                {
                    "payment_id": payment_id,
                    "paymentId": payment_id,
                    "reference": ms_ref,
                    "MS_reference": ms_ref,
                    "status": "ACCEPTED_SETTLEMENT_IN_PROCESS",
                    "confirmation_number": f"MS-CNF-{uuid.uuid4().hex[:10].upper()}",
                    "message_type": "pacs.008.001.08",
                    "glPosted": gl_posted,
                    "uetr": uetr,
                    "koreId": kore_id,
                },
            )
            return

        self._json_response(404, {"error": "not_found", "path": path})

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path.startswith("/morgan_stanley/citiconnect/v1/payments/") and path.endswith("/status"):
            parts = path.strip("/").split("/")
            payment_id = parts[-2] if len(parts) >= 2 else ""
            self._json_response(
                200,
                {
                    "payment_id": payment_id,
                    "status": "ACCEPTED_SETTLEMENT_IN_PROCESS",
                    "glPosted": True,
                },
            )
            return
        if path in ("/health", "/healthz"):
            self._json_response(200, {"status": "ok", "service": "ms-vale-proxy"})
            return
        self._json_response(404, {"error": "not_found"})


def main() -> None:
    port = int(os.environ.get("PORT", "8080"))
    host = os.environ.get("HOST", "0.0.0.0")
    HTTPServer((host, port), Handler).serve_forever()


if __name__ == "__main__":
    main()
