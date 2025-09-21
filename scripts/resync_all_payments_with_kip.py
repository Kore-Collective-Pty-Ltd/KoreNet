import os
import json
import time
import uuid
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

def _auth_headers(method: str, url: str, body_dict: Optional[Dict[str, Any]]) -> Dict[str, str]:
    auth_mode = os.getenv("LICK_AUTH_MODE", "auto")
    lick_bearer = os.getenv("LICK_BEARER") or os.getenv("LICK_TOKEN")
    if auth_mode in ("hmac", "auto") and _hmac_secret_bytes():
        body_json = json.dumps(body_dict or {}, separators=(",", ":"))
        return _lick_hmac_headers(body_json)
    if auth_mode in ("bearer", "auto") and lick_bearer:
        return {"Authorization": f"Bearer {lick_bearer}"}
    return {}

def _fetch_all_payments(session: Session, page_size: int = 1000, since: Optional[str] = None, until: Optional[str] = None) -> List[Dict[str, Any]]:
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
        return datetime.utcnow()

def _is_numeric_account(val: str) -> bool:
    return val.isdigit() if val else False

def _payment_to_ctx(p: Dict[str, Any]) -> PaymentContext:
    pid = _coerce_str(p.get("pid") or p.get("paymentId") or p.get("id"), f"PID-{int(time.time())}")
    uetr = _coerce_str(p.get("uetr") or p.get("UETR") or p.get("uetr_id"), f"UETR-{int(time.time())}")
    trn = _coerce_str(p.get("trn") or p.get("reference") or p.get("txRef") or f"TRN{datetime.utcnow().strftime('%Y%m%d%H%M%S')}")
    amount_raw = p.get("amount") or p.get("value") or 0
    try:
        amount = float(amount_raw)
    except Exception:
        amount = 0.0
    ccy = _coerce_str(p.get("currency") or p.get("ccy") or "USD")
    sender_bic = _coerce_str(p.get("senderBic") or p.get("sender_bic") or p.get("debtor_bic") or "KORENETVXXX")
    receiver_bic = _coerce_str(p.get("receiverBic") or p.get("receiver_bic") or p.get("creditor_bic") or "KORENETVXXX")
    ordering = _coerce_str(p.get("orderingCustomer") or p.get("debtor_name") or p.get("fromName") or "Kore Treasury")
    beneficiary_name = _coerce_str(p.get("beneficiaryName") or p.get("creditor_name") or p.get("toName") or "Unknown Beneficiary")
    beneficiary_account = _coerce_str(p.get("beneficiaryAccount") or p.get("creditor_account") or p.get("toAccount") or "0000000000")
    kore_id = _coerce_str(p.get("koreId") or p.get("kore_id") or os.getenv("DEFAULT_KORE_ID", "KORE-TXN-AAAA1111-BBBB"))
    mode = _coerce_str(p.get("message_format") or p.get("format") or "swift").lower()
    if mode not in ("swift", "iso"):
        mode = "swift"
    beneficiary_country = _coerce_str(p.get("beneficiaryCountry") or p.get("country") or p.get("creditor_country") or "ZA")
    value_date = _parse_value_date(p.get("valueDate") or p.get("value_date") or p.get("date"))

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
                if name.endswith(".pdf") or name.endswith(".docx") or name.endswith(".json"):
                    return True
            if ctx.uetr and ctx.uetr in name:
                if name.endswith(".pdf") or name.endswith(".docx") or name.endswith(".json"):
                    return True
    except FileNotFoundError:
        return False
    return False

def resync_all(out_dir: str = OUT_DIR, layout: str = DEFAULT_LAYOUT, page_size: int = 1000, since: Optional[str] = None, until: Optional[str] = None, force: bool = False, append_pdfs: Optional[List[str]] = None) -> Dict[str, Any]:
    os.makedirs(out_dir, exist_ok=True)
    session = Session()
    payments = _fetch_all_payments(session, page_size=page_size, since=since, until=until)
    results: Dict[str, Any] = {"count": 0, "skipped": 0, "packs": []}
    for p in payments:
        try:
            ctx = _payment_to_ctx(p)
            if not force and _pack_exists(out_dir, ctx):
                results["skipped"] += 1
                results["packs"].append({"pid": ctx.pid, "uetr": ctx.uetr, "skipped": True})
                continue
            pack = build_kip_pack(ctx, out_dir, layout=layout, append_pdfs=append_pdfs or [])
            results["packs"].append({"pid": ctx.pid, "uetr": ctx.uetr, "paths": pack})
            results["count"] += 1
        except Exception as e:
            results["packs"].append({"pid": p.get("pid") or p.get("id"), "error": str(e)})
            continue
    index_path = os.path.join(out_dir, f"resync_index_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json")
    try:
        with open(index_path, "w") as f:
            json.dump(results, f, indent=2)
    except Exception:
        pass
    return results

def _parse_cli_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Resync all historical payments and generate KIP packs")
    parser.add_argument("--out-dir", default=OUT_DIR)
    parser.add_argument("--layout", default=DEFAULT_LAYOUT, choices=["full", "slip"])
    parser.add_argument("--page-size", type=int, default=1000)
    parser.add_argument("--since", default=None, help="ISO date e.g. 2025-01-01")
    parser.add_argument("--until", default=None, help="ISO date e.g. 2025-12-31")
    parser.add_argument("--force", action="store_true", help="Regenerate even if outputs exist")
    parser.add_argument("--append-pdf", action="append", default=[], help="Path to additional PDF(s) to append")
    return parser.parse_args()

if __name__ == "__main__":
    args = _parse_cli_args()
    res = resync_all(out_dir=args.out_dir, layout=args.layout, page_size=args.page_size, since=args.since, until=args.until, force=args.force, append_pdfs=args.append_pdf)
    print(json.dumps(res, indent=2))
