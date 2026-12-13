#!/usr/bin/env python3
"""
R3,000 ZAR PayShap — Dual-path submission
  Path 1: KoreNet payments-sa (Service Bus → BankservHttpAdapter → api.bankserv.co.za)
  Path 2: CapitecConnector (Python SARailConnector → PayShap)

Payment:
  Source  : Capitec Business — Kore Collective Operational Treasury
            Account 470010XXXXXX3202 (branch 470010)
  Beneficiary: BW MAIDEN  proxy 0607430003@FNB
  Amount  : R3,000.00 ZAR
  Rail    : PayShap (instant, T+0)
"""

import sys, os, json, hmac, hashlib, uuid, time, base64, logging
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from pathlib import Path

import requests
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

try:
    import jwt as pyjwt
    JWT_AVAILABLE = True
except ImportError:
    JWT_AVAILABLE = False

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
log = logging.getLogger("dual_send")

# ── Constants ─────────────────────────────────────────────────────────────────

API_BASE = "https://api.korenet.cloud"
AMOUNT   = Decimal("3000.00")
CURRENCY = "ZAR"

SERVICEBUS_CONN = os.environ.get("AZURE_SERVICEBUS_CONNECTION_STRING") or os.environ.get("KORENET_SB_CONNECTION_STRING")
if not SERVICEBUS_CONN:
    raise RuntimeError(
        "Service Bus connection string not found. "
        "Set AZURE_SERVICEBUS_CONNECTION_STRING or KORENET_SB_CONNECTION_STRING from Key Vault."
    )

SOURCE = {
    "vault_id":  "VAULT-CAPITEC-COMMERCIAL-TREASURY-1764772322",
    "bank":      "Capitec Bank Limited",
    "bic":       "CABLZAJJ",
    "branch":    "470010",
    "account":   "470010XXXXXX3202",
    "entity":    "Kore Collective Pty Ltd",
}

BENEFICIARY = {
    "name":      "BW MAIDEN",
    "proxy":     "0607430003@FNB",
    "bank":      "First National Bank",
    "bic":       "FIRNZAJJ",
    "branch":    "250655",
}

# W26 credential scrub: JWT + LICK secrets come ONLY from env / Key Vault —
# no literals. Fail closed when unset.
JWT_SECRET  = os.environ.get("KORENET_JWT_SECRET") or os.environ.get("JWT_SECRET")
if not JWT_SECRET:
    raise RuntimeError("KORENET_JWT_SECRET (or JWT_SECRET) env var is required (W26)")
LICK_KEY    = os.getenv("KORE_LICK_HMAC_KEY")
LICK_ALTS   = [
    k for k in (
        os.getenv("KORE_LICK_HMAC_KEY"),
        os.getenv("UNIVERSAL_LICK_HMAC_KEY"),
        os.getenv("LICK_SECRET_KEY"),
    ) if k
]
if not LICK_ALTS:
    raise RuntimeError(
        "KORE_LICK_HMAC_KEY / UNIVERSAL_LICK_HMAC_KEY / LICK_SECRET_KEY env "
        "var is required (W26 — no hardcoded LICK fallback)"
    )

# ── Auth helpers ──────────────────────────────────────────────────────────────

def _key_bytes(k: str) -> bytes:
    try:    return base64.b64decode(k)
    except: return k.encode()

def _derive_jwt_key() -> bytes:
    raw = JWT_SECRET.encode()
    for fn in [
        lambda r: base64.b64decode(base64.b64decode(r).decode()),
        lambda r: base64.b64decode(r),
    ]:
        try:
            kb = fn(raw)
            if len(kb) in (16, 24, 32): return kb
        except: pass
    kb = raw
    if len(kb) not in (16, 24, 32):
        kb = hashlib.sha256(kb).digest()
    return kb

def _build_jwt() -> str:
    now = int(time.time())
    claims = {"sub": "korenet-admin", "role": ["SuperAdmin", "transfers.write"],
               "iss": "korenet.cloud", "aud": "api.korenet.cloud",
               "iat": now, "exp": now + 3600}
    key = _derive_jwt_key()
    if JWT_AVAILABLE:
        return pyjwt.encode(claims, key, algorithm="HS256")
    def b64u(b): return base64.urlsafe_b64encode(b).rstrip(b"=").decode()
    h = b64u(b'{"alg":"HS256","typ":"JWT"}')
    p = b64u(json.dumps(claims, separators=(",",":")).encode())
    sig = hmac.new(key, f"{h}.{p}".encode(), hashlib.sha256).digest()
    return f"{h}.{p}.{b64u(sig)}"

def _lick_sig(body_str: str, ts: int, key_str: str) -> str:
    try:    canonical = json.dumps(json.loads(body_str), separators=(",",":"))
    except: canonical = body_str.strip()
    msg = (canonical + "\n" + str(ts)).encode()
    return hmac.new(_key_bytes(key_str), msg, hashlib.sha256).hexdigest()

def _call(method: str, path: str, body: dict | None = None, label="") -> dict:
    url  = API_BASE + path
    ts   = int(time.time() * 1000)
    jwt  = _build_jwt()
    bs   = json.dumps(body, separators=(",",":")) if body else ""
    data = bs.encode() if body else None
    tag  = label or f"{method} {path}"
    log.info("→ %s", tag)
    for k in LICK_ALTS:
        sig = _lick_sig(bs, ts, k)
        hdrs = {
            "Content-Type":     "application/json",
            "Authorization":    f"Bearer {jwt}",
            "x-lick-ts":        str(ts),
            "x-lick-sig":       sig,
            "x-lick-signer":    "bryan-maiden",
            "x-korenet-client": "DualSend/1.0",
            "x-kore-vault":     SOURCE["vault_id"],
            "x-request-id":     uuid.uuid4().hex,
        }
        try:
            r = requests.request(method, url, headers=hdrs, data=data,
                                 timeout=30, verify=False)
            try:    rd = r.json()
            except: rd = {"raw": r.text[:400]}
            if r.status_code != 401:
                icon = "✅" if r.status_code < 300 else ("⚠️" if r.status_code < 500 else "❌")
                log.info("  %s HTTP %d (key=%.16s…)", icon, r.status_code, k)
                return {"status": r.status_code, "body": rd, "ok": r.status_code < 300}
        except Exception as exc:
            log.warning("  ⚠️  %s", exc)
            return {"status": 0, "body": {"error": str(exc)}, "ok": False}
    return {"status": 401, "body": {"error": "all LICK keys rejected"}, "ok": False}

# ═══════════════════════════════════════════════════════════════════════════════
# PATH 1 — payments-sa Service Bus (TransactionCreated → BankservHttpAdapter)
# ═══════════════════════════════════════════════════════════════════════════════

def send_via_payments_sa():
    log.info("")
    log.info("══════════════════════════════════════════════════")
    log.info("PATH 1  — KoreNet payments-sa (Service Bus path)")
    log.info("══════════════════════════════════════════════════")

    kore_id = f"KN-{uuid.uuid4().hex[:16].upper()}"
    uetr    = str(uuid.uuid4())

    # ── 1a: POST /api/v1/payment/execute ──────────────────────────────────────
    log.info("\n[1a] POST /api/v1/payment/execute (PaymentExecutionController)")
    exec_body = {
        "sourceVaultId":      SOURCE["vault_id"],
        "beneficiaryName":    BENEFICIARY["name"],
        "beneficiaryAccount": BENEFICIARY["proxy"],
        "amount":             float(AMOUNT),
        "currency":           CURRENCY,
        "paymentType":        "PayShap",
        "reference":          f"R3000-PAYSHAP-{kore_id}",
        "koreId":             kore_id,
        "uetr":               uetr,
        "debtorBankBic":      SOURCE["bic"],
        "creditorBankBic":    BENEFICIARY["bic"],
        "debtorAccount":      SOURCE["account"],
        "debtorBranchCode":   SOURCE["branch"],
        "creditorProxy":      BENEFICIARY["proxy"],
        "creditorProxyType":  "MOBILE_PAYSHAP",
    }
    r1a = _call("POST", "/api/v1/payment/execute", exec_body,
                label="POST /api/v1/payment/execute")
    log.info("  result: %s", json.dumps(r1a["body"], indent=2, default=str)[:800])

    # ── 1b: Service Bus — publish TransactionCreated to payments-sa-transactions
    log.info("\n[1b] Azure Service Bus → payments-sa-transactions topic")
    try:
        from azure.servicebus import ServiceBusClient, ServiceBusMessage

        tx_msg = {
            "eventType":   "TransactionCreated",
            "koreId":      kore_id,
            "uetr":        uetr,
            "amount":      float(AMOUNT),
            "currency":    CURRENCY,
            "rail":        "PayShap",
            "debtorAccount":    SOURCE["account"],
            "debtorBranch":     SOURCE["branch"],
            "debtorName":       SOURCE["entity"],
            "debtorBic":        SOURCE["bic"],
            "creditorAccount":  BENEFICIARY["proxy"],
            "creditorBranch":   BENEFICIARY["branch"],
            "creditorName":     BENEFICIARY["name"],
            "creditorBic":      BENEFICIARY["bic"],
            "valueDate":        datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "remittanceInfo":   "R3000 PayShap BW MAIDEN",
            "instructionId":    kore_id,
            "transactionType":  "CREDIT",
            "submittedAt":      datetime.now(timezone.utc).isoformat(),
        }

        msg_body = json.dumps(tx_msg, separators=(",", ":"))
        sb_msg = ServiceBusMessage(
            body=msg_body,
            message_id=kore_id,
            correlation_id=uetr,
            subject="TransactionCreated",
            application_properties={"EventType": "TransactionCreated", "Rail": "PayShap"},
        )

        with ServiceBusClient.from_connection_string(SERVICEBUS_CONN) as client:
            with client.get_topic_sender("payments-sa-transactions") as sender:
                sender.send_messages(sb_msg)

        log.info("  ✅ Message published to payments-sa-transactions  messageId=%s", kore_id)
        log.info("     payments-sa pod will pick this up via BankservHttpAdapter")
        log.info("     Watch: kubectl logs -n korenet -l app=korenet-payments-sa --since=60s")
        r1b = {"published": True, "topic": "payments-sa-transactions",
               "messageId": kore_id, "eventType": "TransactionCreated"}

    except ImportError:
        log.warning("  azure-servicebus not installed. Running: pip install azure-servicebus")
        import subprocess
        subprocess.run([sys.executable, "-m", "pip", "install", "azure-servicebus", "-q"])
        log.warning("  Re-run this script to send via Service Bus.")
        r1b = {"published": False, "error": "azure-servicebus not installed (now installed, re-run)"}
    except Exception as exc:
        log.error("  ❌ Service Bus publish failed: %s", exc)
        r1b = {"published": False, "error": str(exc)}

    return {"exec_api": r1a, "servicebus": r1b, "koreId": kore_id, "uetr": uetr}

# ═══════════════════════════════════════════════════════════════════════════════
# PATH 2 — CapitecConnector (korenet_infrastructure.banking_rails)
# ═══════════════════════════════════════════════════════════════════════════════

def send_via_capitec_connector():
    log.info("")
    log.info("══════════════════════════════════════════════════")
    log.info("PATH 2  — CapitecConnector (Python SARailConnector)")
    log.info("══════════════════════════════════════════════════")

    # Add repo root so imports work
    repo_root = Path(__file__).parent
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))

    try:
        from korenet_infrastructure.banking_rails import CapitecConnector
        from korenet_infrastructure.banking_rails.base import (
            BankingRailType, PaymentRequest
        )
    except ImportError as exc:
        log.error("  ❌ Cannot import CapitecConnector: %s", exc)
        return {"status": "import_error", "error": str(exc)}

    kore_id = f"CC-{uuid.uuid4().hex[:16].upper()}"
    uetr    = str(uuid.uuid4())

    connector = CapitecConnector(rail_type=BankingRailType.PAYSHAP)

    credentials = {
        "client_id":     "korenet-capitec-client",
        "client_secret": os.getenv("CAPITEC_CLIENT_SECRET") or os.environ["KORE_LICK_HMAC_KEY"],
        "api_base_url":  API_BASE,
        "token_url":     f"{API_BASE}/oauth/token",
    }

    log.info("[2a] Connecting CapitecConnector (PAYSHAP rail)…")
    connected = connector.connect(credentials)
    log.info("     connected=%s  status=%s", connected, connector.connectivity_status)

    health = connector.health_check()
    log.info("[2b] Health: %s", json.dumps(health, indent=2, default=str))

    log.info("[2c] Initiating PayShap payment via CapitecConnector.initiate_payment()…")
    req = PaymentRequest(
        kore_id          = kore_id,
        uetr             = uetr,
        amount           = float(AMOUNT),
        currency         = CURRENCY,
        rail_type        = BankingRailType.PAYSHAP,
        urgency          = "express",
        sender_name      = SOURCE["entity"],
        sender_account   = SOURCE["account"],
        sender_bic       = SOURCE["bic"],
        beneficiary_name    = BENEFICIARY["name"],
        beneficiary_account = BENEFICIARY["proxy"],
        beneficiary_bic     = BENEFICIARY["bic"],
        payment_reference   = f"R3000-CC-{kore_id}",
        remittance_info     = "R3000.00 ZAR PayShap BW MAIDEN 0607430003@FNB",
    )

    response = connector.initiate_payment(req)

    log.info("\n  ── CapitecConnector response ──")
    log.info("  status          : %s", response.status.value)
    log.info("  rail_status     : %s", response.rail_status)
    log.info("  rail_payment_id : %s", response.rail_payment_id)
    log.info("  rail_reference  : %s", response.rail_reference)
    log.info("  settlement_ref  : %s", response.settlement_reference)
    log.info("  sarb_reference  : %s", response.sarb_reference)
    log.info("  confirmation_no : %s", response.confirmation_number)
    log.info("  settlement_date : %s", response.settlement_date)
    log.info("  fee             : %s %s", response.fee_currency, response.fee_amount)
    log.info("  submitted_at    : %s", response.submitted_at)
    if response.error_message:
        log.error("  error           : %s (%s)", response.error_message, response.error_code)

    # Capture confirmation slip
    if response.rail_payment_id and response.status.value not in ("REJECTED", "FAILED"):
        log.info("\n[2d] Capturing bank slip for %s…", response.rail_payment_id)
        slip = connector.capture_slip(response.rail_payment_id)
        log.info("  slip.slip_id   : %s", slip.slip_id)
        log.info("  slip.hash      : %s", slip.content_hash[:24] if slip.content_hash else "n/a")

    return {
        "status":           response.status.value,
        "rail_status":      response.rail_status,
        "rail_payment_id":  response.rail_payment_id,
        "rail_reference":   response.rail_reference,
        "settlement_ref":   response.settlement_reference,
        "sarb_reference":   response.sarb_reference,
        "confirmation_no":  response.confirmation_number,
        "settlement_date":  response.settlement_date,
        "koreId":           kore_id,
        "uetr":             uetr,
        "error":            response.error_message,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════════════

def main():
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    log.info("R3,000 ZAR PayShap — dual-path send — %s", ts)
    log.info("Source  : %s / %s", SOURCE["entity"], SOURCE["account"])
    log.info("To      : %s  %s", BENEFICIARY["name"], BENEFICIARY["proxy"])
    log.info("")

    results = {}

    # Path 1 — payments-sa
    try:
        results["payments_sa"] = send_via_payments_sa()
    except Exception as exc:
        log.exception("payments-sa path error: %s", exc)
        results["payments_sa"] = {"error": str(exc)}

    # Path 2 — CapitecConnector
    try:
        results["capitec_connector"] = send_via_capitec_connector()
    except Exception as exc:
        log.exception("CapitecConnector path error: %s", exc)
        results["capitec_connector"] = {"error": str(exc)}

    # ── Summary ───────────────────────────────────────────────────────────────
    log.info("")
    log.info("═══════════════════════  SUMMARY  ════════════════════════")

    sa = results.get("payments_sa", {})
    log.info("payments-sa /api/v1/payment/execute  HTTP %s  ok=%s",
             sa.get("exec_api", {}).get("status"), sa.get("exec_api", {}).get("ok"))
    log.info("payments-sa Service Bus publish      published=%s",
             sa.get("servicebus", {}).get("published"))
    log.info("payments-sa koreId                   %s", sa.get("koreId"))

    cc = results.get("capitec_connector", {})
    log.info("CapitecConnector status              %s", cc.get("status"))
    log.info("CapitecConnector rail_payment_id     %s", cc.get("rail_payment_id"))
    log.info("CapitecConnector rail_reference      %s", cc.get("rail_reference"))
    log.info("CapitecConnector sarb_reference      %s", cc.get("sarb_reference"))
    log.info("CapitecConnector settlement_date     %s", cc.get("settlement_date"))

    log.info("═══════════════════════════════════════════════════════════")

    # Save full results
    out = Path(__file__).parent / f"dual_send_results_{ts}.json"
    out.write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")
    log.info("Full results → %s", out)

    return results


if __name__ == "__main__":
    main()
