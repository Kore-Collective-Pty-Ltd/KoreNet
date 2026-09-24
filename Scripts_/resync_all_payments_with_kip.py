import os
import sys
import json
import time
import uuid
import hmac
import base64
import hashlib
import argparse
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from requests import Session
from requests.exceptions import RequestException

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kip_pack.pack_builder import PaymentContext, build_kip_pack

API_BASE_URL = (
    os.getenv("KORE_VAULT_ENDPOINT")
    or os.getenv("KORENET_API_URL")
    or "https://api.korenet.cloud/api/v1"
)
OUT_DIR = os.getenv("KIP_OUT_DIR", "kip_out_resync")
DEFAULT_BANK_STYLE = os.getenv("KIP_BANK_STYLE", "hsbc_hk")
DEFAULT_LAYOUT = os.getenv("KIP_LAYOUT", "full")

_LAST_PAYMENTS: List[Dict[str, Any]] = []
import hmac
import base64
import hashlib
import argparse
from datetime import datetime
from typing import List, Dict, Any, Optional
from requests import Session
from requests.exceptions import RequestException
from kip_pack.pack_builder import PaymentContext, build_kip_pack

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
OUT_DIR = os.getenv("KIP_OUT_DIR", "kip_out_resync")
DEFAULT_BANK_STYLE = os.getenv("KIP_BANK_STYLE", "hsbc_hk")
DEFAULT_LAYOUT = os.getenv("KIP_LAYOUT", "full")

_LAST_PAYMENTS: List[Dict[str, Any]] = []


def _hmac_secret_bytes() -> Optional[bytes]:
    lick_secret = os.getenv("LICK_SECRET")
    lick_hmac_secret_env = os.getenv("LICK_HMAC_SECRET")
    secret = ((lick_secret or lick_hmac_secret_env) or "").strip()
    if not secret:
        return None
    try:
        return base64.b64decode(secret)
    except Exception:
        return secret.encode("utf-8")


def _lick_hmac_headers(body_json: str) -> Dict[str, str]:
    secret = _hmac_secret_bytes()
    if not secret:
        return {}
    ts = str(int(time.time()))
    msg = (body_json or "") + ts
    sig = hmac.new(secret, msg.encode("utf-8"), hashlib.sha256).hexdigest()
    return {
        "x-lick-ts": ts,
        "x-lick-sig": sig,
        "content-type": "application/json",
        "x-sentinel-trace": str(uuid.uuid4()),
        "idempotency_key": str(uuid.uuid4()),
    }


def _auth_headers(
    method: str, url: str, body_dict: Optional[Dict[str, Any]]
) -> Dict[str, str]:
    auth_mode = os.getenv("LICK_AUTH_MODE", "auto")
    lick_bearer = os.getenv("LICK_BEARER") or os.getenv("LICK_TOKEN")
    if auth_mode in ("hmac", "auto") and _hmac_secret_bytes():
        body_json = json.dumps(body_dict or {}, separators=(",", ":"))
        return _lick_hmac_headers(body_json)
    if auth_mode in ("bearer", "auto") and lick_bearer:
        return {"Authorization": f"Bearer {lick_bearer}"}
    return {}


def _grpc_metadata_from_auth(body: Dict[str, Any]) -> List[Tuple[str, str]]:
    h = _auth_headers("GET", "grpc://payments.history", body)
    return [(k.lower(), v) for k, v in h.items()]


def _fetch_all_payments_grpc(
    grpc_url: str,
    page_size: int = 100,
    since: Optional[str] = None,
    until: Optional[str] = None,
) -> List[Dict[str, Any]]:
    try:
        import grpc
    except Exception as e:
        raise RuntimeError(f"grpc is not available: {e}")

    items: List[Dict[str, Any]] = []
    page = 1
    backoff = 1.0
    creds = None
    try:
        import grpc

        creds = grpc.ssl_channel_credentials()
    except Exception:
        creds = None

    try:
        from fabric.payments.v1 import payments_pb2, payments_pb2_grpc  # type: ignore
    except Exception as e:
        raise RuntimeError(f"gRPC stubs not available: {e}")

    channel = (
        grpc.secure_channel(grpc_url, creds)
        if creds
        else grpc.insecure_channel(grpc_url)
    )
    stub = payments_pb2_grpc.PaymentsStub(channel)
    while True:
        req = payments_pb2.ListPaymentsRequest(
            page=page, page_size=page_size, since=since or "", until=until or ""
        )
        try:
            md = _grpc_metadata_from_auth(
                {"page": page, "pageSize": page_size, "since": since, "until": until}
            )
            resp = stub.ListPayments(req, timeout=30, metadata=md)
        except Exception:
            if backoff > 16:
                break
            time.sleep(backoff)
            backoff *= 2
            continue
        page_items: List[Dict[str, Any]] = []
        for p in resp.items:
            try:
                if getattr(p, "json", None):
                    page_items.append(json.loads(p.json))
                    continue
            except Exception:
                pass
            page_items.append(
                {
                    "pid": getattr(p, "pid", ""),
                    "uetr": getattr(p, "uetr", ""),
                    "trn": getattr(p, "trn", ""),
                    "amount": getattr(p, "amount", 0),
                    "currency": getattr(p, "currency", ""),
                    "senderBic": getattr(p, "sender_bic", "")
                    or getattr(p, "senderBic", ""),
                    "receiverBic": getattr(p, "receiver_bic", "")
                    or getattr(p, "receiverBic", ""),
                    "orderingCustomer": getattr(p, "ordering_customer", ""),
                    "beneficiaryName": getattr(p, "beneficiary_name", ""),
                    "beneficiaryAccount": getattr(p, "beneficiary_account", ""),
                    "koreId": getattr(p, "kore_id", ""),
                    "message_format": getattr(p, "message_format", "")
                    or getattr(p, "messageFormat", ""),
                    "beneficiaryCountry": getattr(p, "beneficiary_country", ""),
                    "valueDate": getattr(p, "value_date", ""),
                }
            )
        items.extend(page_items)
        if not page_items or len(page_items) < page_size:
            break
        page += 1
    return items


def _fetch_all_payments_rest_wrapper(
    page_size: int, since: Optional[str], until: Optional[str]
) -> List[Dict[str, Any]]:
    session = Session()
    return _fetch_all_payments(session, page_size=page_size, since=since, until=until)


def _fetch_all_payments_transport(
    transport: str,
    grpc_url: str,
    page_size: int,
    since: Optional[str],
    until: Optional[str],
) -> List[Dict[str, Any]]:
    force_offline = os.getenv("KIP_FORCE_OFFLINE", "0") == "1"
    offline = os.getenv("KIP_OFFLINE_PAYMENTS_JSON")
    if force_offline and offline and os.path.exists(offline):
        session = Session()
        return _fetch_all_payments(
            session, page_size=page_size, since=since, until=until
        )
    transport = (transport or "grpc").lower()
    if transport == "rest":
        return _fetch_all_payments_rest_wrapper(page_size, since, until)
    if transport == "grpc":
        try:
            return _fetch_all_payments_grpc(
                grpc_url, page_size=page_size, since=since, until=until
            )
        except Exception:
            return _fetch_all_payments_rest_wrapper(page_size, since, until)
    try:
        return _fetch_all_payments_grpc(
            grpc_url, page_size=page_size, since=since, until=until
        )
    except Exception:
        return _fetch_all_payments_rest_wrapper(page_size, since, until)


def _fetch_all_payments(
    session: Session,
    page_size: int = 1000,
    since: Optional[str] = None,
    until: Optional[str] = None,
) -> List[Dict[str, Any]]:
    global _LAST_PAYMENTS
    offline = os.getenv("KIP_OFFLINE_PAYMENTS_JSON")
    force_offline = os.getenv("KIP_FORCE_OFFLINE", "0") == "1"
    if force_offline and offline and os.path.exists(offline):
        try:
            with open(offline, "r") as f:
                data = json.load(f)
                _LAST_PAYMENTS = data or _LAST_PAYMENTS
                return data
        except Exception:
            return _LAST_PAYMENTS or []
    url_base = f"{API_BASE_URL}/payments/history"
    page = 1
    items: List[Dict[str, Any]] = []
    backoff = 1.0
    while True:
        params: Dict[str, Any] = {"page": page, "pageSize": page_size}
        if since:
            params["since"] = since
        if until:
            params["until"] = until
        headers = _auth_headers("GET", url_base, None)
        try:
            resp = session.get(url_base, headers=headers, params=params, timeout=30)
            resp.raise_for_status()
            data = resp.json()
        except RequestException as e:
            print(f"⚠ Failed to fetch page {page} from KoreNet API: {e}")
            if offline and os.path.exists(offline):
                try:
                    with open(offline, "r") as f:
                        data = json.load(f)
                        _LAST_PAYMENTS = data or _LAST_PAYMENTS
                        return data
                except Exception:
                    return _LAST_PAYMENTS or items
            if backoff > 16:
                return _LAST_PAYMENTS or items
            time.sleep(backoff)
            backoff *= 2
            continue
        if isinstance(data, list):
            items.extend(data)
            if len(data) < page_size:
                break
            page += 1
        elif isinstance(data, dict):
            page_items = data.get("items") or []
            items.extend(page_items)
            next_page = data.get("nextPage")
            if next_page:
                try:
                    page = int(next_page)
                except Exception:
                    page += 1
            else:
                if len(page_items) < page_size:
                    break
                page += 1
        else:
            break
    if items:
        _LAST_PAYMENTS = items
    return items or _LAST_PAYMENTS


def _coerce_str(v: Any, default: str = "") -> str:
    return str(v) if v is not None else default


def _parse_value_date(v: Any) -> datetime:
    if isinstance(v, datetime):
        return v
    try:
        return datetime.strptime(str(v), "%Y-%m-%d")
    except Exception:
        return datetime.now(timezone.utc)


def _is_numeric_account(val: str) -> bool:
    return val.isdigit() if val else False


def _payment_to_ctx(p: Dict[str, Any]) -> PaymentContext:
    pid = _coerce_str(
        p.get("pid") or p.get("paymentId") or p.get("id"), f"PID-{int(time.time())}"
    )
    uetr = _coerce_str(
        p.get("uetr") or p.get("UETR") or p.get("uetr_id"), f"UETR-{int(time.time())}"
    )
    trn = _coerce_str(
        p.get("trn")
        or p.get("reference")
        or p.get("txRef")
        or f"TRN{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    )
    amount_raw = p.get("amount") or p.get("value") or 0
    try:
        amount = float(amount_raw)
    except Exception:
        amount = 0.0
    ccy = _coerce_str(p.get("currency") or p.get("ccy") or "USD")
    sender_bic = _coerce_str(
        p.get("senderBic") or p.get("sender_bic") or p.get("debtor_bic") or "INVEZAJJ"
    )
    receiver_bic = _coerce_str(
        p.get("receiverBic")
        or p.get("receiver_bic")
        or p.get("creditor_bic")
        or "KORENETVXXX"
    )
    ordering = _coerce_str(
        p.get("orderingCustomer")
        or p.get("debtor_name")
        or p.get("fromName")
        or "MARJORIE BINGHAM - INVESTEC NOSTRO"
    )
    beneficiary_name = _coerce_str(
        p.get("beneficiaryName")
        or p.get("creditor_name")
        or p.get("toName")
        or "Unknown Beneficiary"
    )
    beneficiary_account = _coerce_str(
        p.get("beneficiaryAccount")
        or p.get("creditor_account")
        or p.get("toAccount")
        or "0000000000"
    )
    kore_id = _coerce_str(
        p.get("koreId")
        or p.get("kore_id")
        or os.getenv("DEFAULT_KORE_ID", "KORE-TXN-AAAA1111-BBBB")
    )
    mode = _coerce_str(p.get("message_format") or p.get("format") or "swift").lower()
    if mode not in ("swift", "iso"):
        mode = "swift"
    beneficiary_country = _coerce_str(
        p.get("beneficiaryCountry")
        or p.get("country")
        or p.get("creditor_country")
        or "ZA"
    )
    value_date = _parse_value_date(
        p.get("valueDate") or p.get("value_date") or p.get("date")
    )

    if not _is_numeric_account(beneficiary_account):
        beneficiary_account = "0000000000"

    return PaymentContext(
        pid=pid,
        uetr=uetr,
        trn=trn,
        amount=amount,
        ccy=ccy,
        value_date=value_date,
        sender_bank_bic=sender_bic,
        receiver_bank_bic=receiver_bic,
        ordering_customer=ordering,
        beneficiary_name=beneficiary_name,
        beneficiary_account=beneficiary_account,
        kore_id=kore_id,
        mode=mode,
        beneficiary_country=beneficiary_country,
        bank_style=os.getenv("KIP_BANK_STYLE", DEFAULT_BANK_STYLE),
    )


def _pack_exists(out_dir: str, ctx: PaymentContext) -> bool:
    try:
        for name in os.listdir(out_dir):
            if ctx.pid and ctx.pid in name:
                if (
                    name.endswith(".pdf")
                    or name.endswith(".docx")
                    or name.endswith(".json")
                ):
                    return True
            if ctx.uetr and ctx.uetr in name:
                if (
                    name.endswith(".pdf")
                    or name.endswith(".docx")
                    or name.endswith(".json")
                ):
                    return True
    except FileNotFoundError:
        return False
    return False


def resync_all(
    out_dir: str = OUT_DIR,
    layout: str = DEFAULT_LAYOUT,
    page_size: int = 1000,
    since: Optional[str] = None,
    until: Optional[str] = None,
    force: bool = False,
    append_pdfs: Optional[List[str]] = None,
    transport: Optional[str] = None,
    grpc_url: Optional[str] = None,
) -> Dict[str, Any]:
    os.makedirs(out_dir, exist_ok=True)
    if transport is None:
        transport = os.getenv("RESYNC_TRANSPORT", "grpc")
    if grpc_url is None:
        grpc_url = (
            os.getenv("FABRIC_GRPC_URL")
            or os.getenv("SENTINEL_GRPC_URL")
            or os.getenv("FABRIC_KORE_GRPC_URL")
            or os.getenv("SENTINEL_GRPC_URL", "fabric.korenet.cloud:443")
        )
    payments = _fetch_all_payments_transport(
        transport, grpc_url, page_size=page_size, since=since, until=until
    )
    results: Dict[str, Any] = {"count": 0, "skipped": 0, "packs": []}
    for p in payments:
        try:
            ctx = _payment_to_ctx(p)
            if not force and _pack_exists(out_dir, ctx):
                results["skipped"] += 1
                results["packs"].append(
                    {"pid": ctx.pid, "uetr": ctx.uetr, "skipped": True}
                )
                continue
            pack = build_kip_pack(
                ctx, out_dir, layout=layout, append_pdfs=append_pdfs or []
            )
            results["packs"].append({"pid": ctx.pid, "uetr": ctx.uetr, "paths": pack})
            results["count"] += 1
        except Exception as e:
            results["packs"].append(
                {"pid": p.get("pid") or p.get("id"), "error": str(e)}
            )
            continue
    index_path = os.path.join(
        out_dir, f"resync_index_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
    )
    try:
        with open(index_path, "w") as f:
            json.dump(results, f, indent=2)
    except Exception:
        pass
    return results


def _parse_cli_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Resync all historical payments and generate KIP packs"
    )
    parser.add_argument("--out-dir", default=OUT_DIR)
    parser.add_argument("--layout", default=DEFAULT_LAYOUT, choices=["full", "slip"])
    parser.add_argument(
        "--page-size", type=int, default=int(os.getenv("KIP_PAGE_SIZE", "1000"))
    )
    parser.add_argument(
        "--since",
        default=os.getenv("KIP_SINCE") or None,
        help="ISO date e.g. 2025-01-01",
    )
    parser.add_argument(
        "--until",
        default=os.getenv("KIP_UNTIL") or None,
        help="ISO date e.g. 2025-12-31",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        default=os.getenv("KIP_FORCE", "0") == "1",
        help="Regenerate even if outputs exist",
    )
    parser.add_argument(
        "--append-pdf",
        action="append",
        default=[],
        help="Path to additional PDF(s) to append",
    )
    parser.add_argument(
        "--transport",
        choices=["grpc", "rest", "auto"],
        default=os.getenv("RESYNC_TRANSPORT", "grpc"),
        help="Transport for history retrieval",
    )
    parser.add_argument(
        "--grpc-url",
        default=os.getenv("FABRIC_GRPC_URL")
        or os.getenv("SENTINEL_GRPC_URL", "fabric.korenet.cloud:443"),
        help="Fabric gRPC endpoint host:port",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_cli_args()
    res = resync_all(
        out_dir=args.out_dir,
        layout=args.layout,
        page_size=args.page_size,
        since=args.since,
        until=args.until,
        force=args.force,
        append_pdfs=args.append_pdf,
        transport=args.transport,
        grpc_url=args.grpc_url,
    )
    print(json.dumps(res, indent=2))
