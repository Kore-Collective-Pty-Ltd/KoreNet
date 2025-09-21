import os
import json
import time
from datetime import datetime
from typing import List, Dict, Any
from requests import Session
from requests.exceptions import RequestException
from kip_pack.pack_builder import PaymentContext, build_kip_pack

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
LICK_BEARER = os.getenv("LICK_BEARER") or os.getenv("LICK_TOKEN")
OUT_DIR = os.getenv("KIP_OUT_DIR", "kip_out_resync")
DEFAULT_BANK_STYLE = os.getenv("KIP_BANK_STYLE", "hsbc_hk")
DEFAULT_LAYOUT = os.getenv("KIP_LAYOUT", "full")

def _fetch_all_payments(session: Session) -> List[Dict[str, Any]]:
    offline = os.getenv("KIP_OFFLINE_PAYMENTS_JSON")
    force_offline = os.getenv("KIP_FORCE_OFFLINE", "0") == "1"
    if force_offline and offline and os.path.exists(offline):
        try:
            with open(offline, "r") as f:
                return json.load(f)
        except Exception:
            return []
    try:
        url = f"{API_BASE_URL}/payments/history"
        headers = {}
        if LICK_BEARER:
            headers["Authorization"] = f"Bearer {LICK_BEARER}"
        resp = session.get(url, headers=headers, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        if isinstance(data, dict) and "items" in data:
            return data["items"]
        if isinstance(data, list):
            return data
        return []
    except RequestException as e:
        print(f"⚠ Failed to fetch payments from KoreNet API: {e}")
        if offline and os.path.exists(offline):
            try:
                with open(offline, "r") as f:
                    return json.load(f)
            except Exception:
                return []
        return []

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

def resync_all(out_dir: str = OUT_DIR, layout: str = DEFAULT_LAYOUT) -> Dict[str, Any]:
    os.makedirs(out_dir, exist_ok=True)
    session = Session()
    payments = _fetch_all_payments(session)
    results = {"count": 0, "packs": []}
    for p in payments:
        try:
            ctx = _payment_to_ctx(p)
            pack = build_kip_pack(ctx, out_dir, layout=layout, append_pdfs=[])
            results["packs"].append({"pid": ctx.pid, "uetr": ctx.uetr, "paths": pack})
            results["count"] += 1
        except Exception as e:
            results["packs"].append({"pid": p.get("pid"), "error": str(e)})
            continue
    index_path = os.path.join(out_dir, f"resync_index_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json")
    try:
        with open(index_path, "w") as f:
            json.dump(results, f, indent=2)
    except Exception:
        pass
    return results

if __name__ == "__main__":
    layout = os.getenv("KIP_LAYOUT", DEFAULT_LAYOUT)
    res = resync_all(OUT_DIR, layout)
    print(json.dumps(res, indent=2))
