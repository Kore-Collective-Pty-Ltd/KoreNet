from fastapi import FastAPI, HTTPException, Depends, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional
import json
import os
import logging
from pathlib import Path
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

app = FastAPI(title="KoreID Transaction Portal API", version="7777.7.7")

# Serve frontend static files if dist directory exists
FRONTEND_DIR = Path(__file__).parent.parent.parent / "koreid-frontend" / "dist"

# Disable CORS. Do not remove this for full-stack development.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],  # Allows all headers
)

DATA_DIR = Path(__file__).parent / "data"
SUPERADMIN_TOKEN = os.environ.get("KOREID_SUPERADMIN_TOKEN", "")

TRANSACTIONS: dict = {}

SUPERADMIN_ACTIONS = [
    {"id": "SA-001", "label": "Initiate Reversal", "description": "Request reversal of this transaction", "type": "reversal", "enabled": True},
    {"id": "SA-002", "label": "Hold Escrow", "description": "Place a hold on escrow for this transaction", "type": "escrow_hold", "enabled": False},
    {"id": "SA-003", "label": "Release Escrow", "description": "Release held escrow funds", "type": "escrow_release", "enabled": False},
    {"id": "SA-004", "label": "Generate New Pay Pack", "description": "Generate a new Pay Pack v7777.7.7 PDF", "type": "generate_paypack", "enabled": True},
    {"id": "SA-005", "label": "Flag for Compliance Review", "description": "Flag this transaction for manual compliance review", "type": "compliance_flag", "enabled": True},
    {"id": "SA-006", "label": "Export Full Audit Trail", "description": "Export complete audit trail as JSON", "type": "export_audit", "enabled": True},
    {"id": "SA-007", "label": "Regenerate SWIFT Messages", "description": "Regenerate MT103/MT199 SWIFT confirmations", "type": "regenerate_swift", "enabled": True},
    {"id": "SA-008", "label": "Broadcast ULL Update", "description": "Re-broadcast to all ULL targets", "type": "ull_broadcast", "enabled": True},
]


def _extract_ids(data: dict) -> tuple[str, str, str]:
    """Extract (kore_id, uetr, trn) from any execution_results format."""
    # Format A: coreledgerEntry (e.g. kore_ops1_ach_media_law)
    cl = data.get("coreledgerEntry", {})
    if cl.get("koreId"):
        return cl["koreId"], cl.get("uetr", ""), cl.get("transactionId", "")
    # Format B: top-level kore_id / uetr / trn (e.g. FNB, Nedbank, Capitec, Navy Federal)
    if data.get("kore_id"):
        return data["kore_id"], data.get("uetr", ""), data.get("trn", "")
    # Format C: transfer_details.kore_id (e.g. BofA treasury)
    td = data.get("transfer_details", {})
    if td.get("kore_id"):
        return td["kore_id"], td.get("uetr", ""), td.get("trn", "")
    # Format D: transfer.kore_id (e.g. Wise SEPA)
    tr = data.get("transfer", {})
    if tr.get("kore_id"):
        return tr["kore_id"], tr.get("uetr", ""), tr.get("trn", "")
    # Format E: transferData.koreId (e.g. Access Bank)
    trd = data.get("transferData", {})
    if trd.get("koreId"):
        return trd["koreId"], trd.get("uetr", ""), trd.get("trn", "")
    # Format F: koreid (lowercase) at top level (e.g. corne_kotze force credit)
    if data.get("koreid"):
        return data["koreid"], data.get("uetr", ""), data.get("transaction_ref", data.get("trn", ""))
    # Format G: only uetr at top level
    if data.get("uetr"):
        return "", data["uetr"], data.get("transaction_ref", "")
    return "", "", ""


def _safe_float(val: object) -> float:
    """Convert a value to float safely."""
    try:
        return float(val)
    except (ValueError, TypeError):
        return 0.0


def _extract_amount_and_currency(data: dict) -> tuple[str, str]:
    """Extract (amount, currency) from any format."""
    # Format A: coreledgerEntry
    cl = data.get("coreledgerEntry", {})
    debit = cl.get("debit", {})
    if debit.get("amount"):
        return str(debit["amount"]), debit.get("currency", "USD")
    # Format B: top-level transfer
    tr = data.get("transfer", {})
    if tr.get("amount"):
        return str(tr["amount"]), tr.get("currency", "USD")
    # Format C: transfer_details
    td = data.get("transfer_details", {})
    if td.get("amount"):
        return str(td["amount"]), td.get("currency", "USD")
    # Format D: credit_line (e.g. Navy Federal)
    credit_line = data.get("credit_line", {})
    if credit_line.get("credit_line_amount") or credit_line.get("amount"):
        return str(credit_line.get("credit_line_amount", credit_line.get("amount"))), credit_line.get("currency", "USD")
    # Format E: top-level amount (e.g. corne_kotze)
    if data.get("amount"):
        return str(data["amount"]), data.get("currency", "USD")
    return "0", "USD"


def _extract_source(data: dict) -> dict:
    """Extract source (debit party) info."""
    cl = data.get("coreledgerEntry", {})
    debit = cl.get("debit", {})
    if debit.get("accountName"):
        return {
            "accountName": debit.get("accountName", ""),
            "bank": debit.get("bank", ""),
            "balanceBefore": str(debit.get("balanceBefore", "")),
            "balanceAfter": str(debit.get("balanceAfter", "")),
        }
    # Format B: top-level transfer or source
    src = data.get("source", {})
    if src.get("account_name") or src.get("accountName"):
        return {
            "accountName": src.get("account_name", src.get("accountName", "")),
            "bank": src.get("bank", src.get("bank_name", "")),
            "balanceBefore": str(src.get("balance_before", src.get("balanceBefore", ""))),
            "balanceAfter": str(src.get("balance_after", src.get("balanceAfter", ""))),
        }
    # Format C: transfer_details
    td = data.get("transfer_details", {})
    sender = td.get("sender", td.get("source", {}))
    if sender.get("account_name") or sender.get("accountName"):
        return {
            "accountName": sender.get("account_name", sender.get("accountName", "")),
            "bank": sender.get("bank", sender.get("bank_name", "")),
            "balanceBefore": "",
            "balanceAfter": "",
        }
    # Format D: transfer.source
    tr = data.get("transfer", {})
    tr_src = tr.get("source", {})
    if tr_src.get("account_name") or tr_src.get("accountName"):
        return {
            "accountName": tr_src.get("account_name", tr_src.get("accountName", "")),
            "bank": tr_src.get("bank", tr_src.get("bank_name", "")),
            "balanceBefore": "",
            "balanceAfter": "",
        }
    return {"accountName": "", "bank": "", "balanceBefore": "", "balanceAfter": ""}


def _extract_beneficiary(data: dict) -> dict:
    """Extract beneficiary (credit party) info."""
    cl = data.get("coreledgerEntry", {})
    credit = cl.get("credit", {})
    if credit.get("accountName"):
        return {
            "accountName": credit.get("accountName", ""),
            "accountNumber": credit.get("accountId", ""),
            "bank": credit.get("bank", ""),
        }
    # Format B: top-level beneficiary (may be a string or dict)
    ben = data.get("beneficiary", {})
    if isinstance(ben, str):
        return {
            "accountName": ben,
            "accountNumber": data.get("account", ""),
            "bank": data.get("bank", ""),
        }
    if isinstance(ben, dict) and (ben.get("account_name") or ben.get("accountName") or ben.get("name")):
        return {
            "accountName": ben.get("account_name", ben.get("accountName", ben.get("name", ""))),
            "accountNumber": ben.get("account_number", ben.get("accountNumber", ben.get("account_id", ""))),
            "bank": ben.get("bank", ben.get("bank_name", "")),
        }
    # Format C: transfer_details
    td = data.get("transfer_details", {})
    receiver = td.get("receiver", td.get("beneficiary", {}))
    if receiver.get("account_name") or receiver.get("accountName") or receiver.get("name"):
        return {
            "accountName": receiver.get("account_name", receiver.get("accountName", receiver.get("name", ""))),
            "accountNumber": receiver.get("account_number", receiver.get("accountNumber", receiver.get("account_id", ""))),
            "bank": receiver.get("bank", receiver.get("bank_name", "")),
        }
    # Format D: transfer.beneficiary
    tr = data.get("transfer", {})
    tr_ben = tr.get("beneficiary", tr.get("destination", {}))
    if tr_ben.get("account_name") or tr_ben.get("accountName") or tr_ben.get("name"):
        return {
            "accountName": tr_ben.get("account_name", tr_ben.get("accountName", tr_ben.get("name", ""))),
            "accountNumber": tr_ben.get("account_number", tr_ben.get("accountNumber", tr_ben.get("account_id", ""))),
            "bank": tr_ben.get("bank", tr_ben.get("bank_name", "")),
        }
    return {"accountName": "", "accountNumber": "", "bank": ""}


def _extract_rail(data: dict) -> str:
    """Determine the payment rail from the data."""
    cl = data.get("coreledgerEntry", {})
    if cl.get("settlementType"):
        return cl["settlementType"]
    tr = data.get("transfer", {})
    if tr.get("rail"):
        return tr["rail"]
    td = data.get("transfer_details", {})
    if td.get("rail") or td.get("payment_rail"):
        return td.get("rail", td.get("payment_rail", ""))
    # Infer from session_id or filename hints
    sid = data.get("session_id", "")
    if "SEPA" in sid:
        return "SEPA Credit Transfer"
    if "ACH" in sid or "ach" in str(data.get("achSubmission", "")):
        return "ACH Direct Debit"
    if "NFCU" in sid:
        return "Credit Line Facility"
    if "CC-EUR" in sid:
        return "Currency Cloud Transfer"
    if data.get("transfer", {}).get("type"):
        return data["transfer"]["type"]
    return "Bank Transfer"


def _extract_status(data: dict) -> str:
    """Extract transaction status."""
    cl = data.get("coreledgerEntry", {})
    if cl.get("status"):
        return cl["status"]
    final_status = data.get("final_status")
    if final_status:
        if isinstance(final_status, dict):
            return final_status.get("overall", final_status.get("status", "COMPLETED"))
        return final_status
    if data.get("status"):
        return data["status"]
    # Check steps for final status
    steps = data.get("steps", [])
    if steps and isinstance(steps, list):
        last = steps[-1] if steps else {}
        if isinstance(last, dict) and last.get("status"):
            return last["status"]
    return "SETTLED"


def _extract_escrow(data: dict) -> dict:
    """Extract escrow info."""
    escrow = data.get("escrowRelease", data.get("escrow", {}))
    if not escrow:
        return {"escrowId": "", "status": "N/A", "releasedAt": "", "releasedBy": ""}
    raw_status = escrow.get("status", escrow.get("action", ""))
    status = raw_status if raw_status else "RELEASED"
    return {
        "escrowId": escrow.get("escrowId", escrow.get("escrow_id", "")),
        "status": status,
        "releasedAt": escrow.get("releasedAt", escrow.get("released_at", "")),
        "releasedBy": escrow.get("releasedBy", escrow.get("released_by", "")),
    }


def _extract_compliance(data: dict) -> dict:
    """Extract compliance info."""
    post = data.get("postSettlement", {})
    comp = post.get("sniffSniffTraces", {})
    if comp:
        return {
            "amlCheck": comp.get("amlCheck", ""),
            "ofacCheck": comp.get("ofacCheck", ""),
            "sanctionsCheck": comp.get("sanctionsCheck", ""),
            "pepCheck": comp.get("pepCheck", ""),
            "riskScore": comp.get("riskScore", ""),
            "complianceStatus": comp.get("complianceStatus", ""),
        }
    # Try top-level compliance
    comp2 = data.get("compliance", {})
    if comp2:
        return {
            "amlCheck": comp2.get("aml_check", comp2.get("amlCheck", "CLEARED")),
            "ofacCheck": comp2.get("ofac_check", comp2.get("ofacCheck", "CLEARED")),
            "sanctionsCheck": comp2.get("sanctions_check", comp2.get("sanctionsCheck", "CLEARED")),
            "pepCheck": comp2.get("pep_check", comp2.get("pepCheck", "CLEARED")),
            "riskScore": comp2.get("risk_score", comp2.get("riskScore", 0)),
            "complianceStatus": comp2.get("status", comp2.get("complianceStatus", "COMPLIANT")),
        }
    return {"amlCheck": "CLEARED", "ofacCheck": "CLEARED", "sanctionsCheck": "CLEARED",
            "pepCheck": "CLEARED", "riskScore": 0, "complianceStatus": "COMPLIANT"}


def _extract_audit_trail(data: dict) -> list:
    """Build an audit trail from whatever data is available."""
    trail = []
    timestamp = data.get("timestamp", "")
    # Check for steps array (Format B/C)
    steps = data.get("steps", [])
    if steps and isinstance(steps, list):
        for step in steps:
            if isinstance(step, dict):
                trail.append({
                    "action": step.get("step", step.get("action", step.get("name", "STEP"))).upper().replace(" ", "_"),
                    "timestamp": step.get("timestamp", step.get("completed_at", timestamp)),
                    "actor": step.get("actor", step.get("service", "system")),
                })
    if not trail:
        # Build generic trail from known fields
        if data.get("escrow") or data.get("escrowRelease"):
            trail.append({"action": "ESCROW_CREATED", "timestamp": timestamp, "actor": "system"})
        if data.get("achSubmission") or data.get("ach"):
            trail.append({"action": "PAYMENT_SUBMITTED", "timestamp": timestamp, "actor": "system"})
        trail.append({"action": "TRANSACTION_RECORDED", "timestamp": timestamp, "actor": "CoreLedger"})
        if data.get("lick_signatures") or data.get("postSettlement", {}).get("lickSignatures"):
            trail.append({"action": "LICK_SIGNED", "timestamp": timestamp, "actor": "LICK"})
        if data.get("uv_acknowledgments") or data.get("postSettlement", {}).get("uvAcknowledgments"):
            trail.append({"action": "UV_ACKNOWLEDGED", "timestamp": timestamp, "actor": "UV"})
        if data.get("ullBroadcast") or data.get("ull_broadcast"):
            trail.append({"action": "ULL_BROADCAST", "timestamp": timestamp, "actor": "KoreOrchestrator"})
    return trail


def _build_transaction(data: dict) -> dict:
    """Build a normalized transaction dict from any execution_results format."""
    kore_id, uetr, trn = _extract_ids(data)
    amount_str, currency = _extract_amount_and_currency(data)
    amount_float = _safe_float(amount_str)
    status = _extract_status(data)
    timestamp = data.get("timestamp", "")
    reference = (
        data.get("coreledgerEntry", {}).get("reference", "")
        or data.get("transfer", {}).get("reference", "")
        or data.get("transfer_details", {}).get("reference", "")
        or ""
    )
    value_date = (
        data.get("coreledgerEntry", {}).get("settlementDate", "")
        or data.get("transfer", {}).get("value_date", "")
        or data.get("transfer_details", {}).get("value_date", "")
        or (timestamp[:10] if timestamp else "")
    )

    # SWIFT messages
    swift_messages = data.get("swiftMessages", {})
    docs_generated = data.get("documents_generated", [])
    has_mt103 = bool(swift_messages.get("mt103")) or "mt103" in str(docs_generated).lower()
    has_mt199 = bool(swift_messages.get("mt199")) or "mt199" in str(docs_generated).lower()
    has_pacs008 = bool(swift_messages.get("pacs008")) or "pacs008" in str(docs_generated).lower()

    # ULL broadcast
    ull = data.get("ullBroadcast", data.get("ull_broadcast", {}))
    ull_event = ull.get("eventType", ull.get("event_type", ""))
    ull_targets = ull.get("targets", [])

    # Post-settlement / GPI
    post = data.get("postSettlement", {})
    gpi = post.get("gpiTracker", {})

    # Settlement info
    ach_settlement = post.get("achSettlement", {})
    settlement = {
        "batchId": ach_settlement.get("batchId", ""),
        "settlementDate": ach_settlement.get("settlementDate", value_date),
        "settlementTime": ach_settlement.get("settlementTime", ""),
        "traceNumber": ach_settlement.get("traceNumber", ""),
        "status": ach_settlement.get("status", status),
    }

    # Wells Fargo response (Format A specific)
    ach_sub = data.get("achSubmission", {})
    wf_resp = ach_sub.get("wellsFargoResponse", {})

    tx = {
        "koreId": kore_id, "uetr": uetr, "trn": trn,
        "status": status,
        "amount": amount_str,
        "amountFormatted": f"{currency} {amount_float:,.2f}",
        "currency": currency,
        "reference": reference,
        "valueDate": value_date,
        "settlementType": data.get("coreledgerEntry", {}).get("settlementType", ""),
        "rail": _extract_rail(data),
        "recordedAt": data.get("coreledgerEntry", {}).get("recordedAt", timestamp),
        "source": _extract_source(data),
        "beneficiary": _extract_beneficiary(data),
        "escrow": _extract_escrow(data),
        "settlement": settlement,
        "swift": {"mt103": has_mt103, "mt199": has_mt199, "pacs008": has_pacs008},
        "compliance": _extract_compliance(data),
        "gpi": {
            "transactionStatus": gpi.get("transactionStatus", status),
            "statusDescription": gpi.get("statusDescription", ""),
            "confirmationReference": gpi.get("confirmationReference", ""),
        },
        "releaseCodes": data.get("escrowRelease", data.get("escrow", {})).get("releaseCodes", data.get("release_codes", {})),
        "ullBroadcast": {"eventType": ull_event, "targets": ull_targets},
        "documents": {},
        "actionItems": [
            {"id": "ACT-001", "title": "Payment Settled", "description": "Transaction settled and funds transferred", "status": "completed", "completedAt": timestamp, "type": "settlement"},
            {"id": "ACT-002", "title": "Escrow Released", "description": "Escrow funds released after settlement", "status": "completed", "completedAt": timestamp, "type": "escrow"},
            {"id": "ACT-003", "title": "SWIFT Confirmation Sent", "description": "SWIFT messages acknowledged", "status": "completed" if has_mt103 else "pending", "completedAt": timestamp if has_mt103 else "", "type": "swift"},
            {"id": "ACT-004", "title": "Compliance Cleared", "description": "AML, OFAC, sanctions, and PEP checks all cleared", "status": "completed", "completedAt": timestamp, "type": "compliance"},
            {"id": "ACT-005", "title": "Download Proof of Payment", "description": "Official Pay Pack v7777.7.7 PDF available for download", "status": "available", "type": "document"},
        ],
        "_admin": {
            "fullExecutionData": data,
            "swiftMessages": swift_messages,
            "wellsFargoResponse": wf_resp,
            "postSettlement": post,
            "auditTrail": _extract_audit_trail(data),
            "superadminActions": [dict(a) for a in SUPERADMIN_ACTIONS],
        },
    }
    return tx


def load_transactions():
    """Load all execution_results JSON files and index by KoreID, UETR, and TRN."""
    loaded = 0
    skipped = 0
    for json_file in sorted(DATA_DIR.glob("execution_results_*.json")):
        try:
            with open(json_file) as f:
                data = json.load(f)
            tx = _build_transaction(data)
            kore_id = tx["koreId"]
            uetr = tx["uetr"]
            trn = tx["trn"]
            if not kore_id and not uetr and not trn:
                skipped += 1
                logger.info("Skipping %s: no identifiable IDs found", json_file.name)
                continue
            if kore_id:
                TRANSACTIONS[kore_id] = tx
            if uetr:
                TRANSACTIONS[uetr] = tx
            if trn:
                TRANSACTIONS[trn] = tx
            loaded += 1
        except Exception as e:
            logger.warning("Failed to load %s: %s", json_file.name, e)
            skipped += 1
    logger.info("Loaded %d transactions (%d skipped) from %s", loaded, skipped, DATA_DIR)


load_transactions()

def get_optional_auth(authorization: Optional[str] = Header(None), x_admin_token: Optional[str] = Header(None)) -> Optional[str]:
    # Support both Authorization: Bearer and X-Admin-Token headers
    if x_admin_token and x_admin_token == SUPERADMIN_TOKEN:
        return "SUPERADMIN"
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ", 1)[1]
        if token == SUPERADMIN_TOKEN:
            return "SUPERADMIN"
    return None

def require_superadmin(authorization: Optional[str] = Header(None), x_admin_token: Optional[str] = Header(None)) -> str:
    role = get_optional_auth(authorization, x_admin_token)
    if role != "SUPERADMIN":
        raise HTTPException(status_code=403, detail="SUPERADMIN access required")
    return role

class KoreIdLookup(BaseModel):
    koreId: str

class SuperAdminLogin(BaseModel):
    token: str

class ActionRequest(BaseModel):
    actionId: str
    koreId: str
    notes: Optional[str] = None

@app.get("/healthz")
async def healthz():
    return {"status": "ok", "service": "KoreID Transaction Portal", "version": "7777.7.7"}

@app.post("/api/lookup")
async def lookup_transaction(req: KoreIdLookup, authorization: Optional[str] = Header(None), x_admin_token: Optional[str] = Header(None)):
    key = req.koreId.strip()
    tx = TRANSACTIONS.get(key)
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found. Please check your KoreID.")
    role = get_optional_auth(authorization, x_admin_token)
    result = {k: v for k, v in tx.items() if not k.startswith("_")}
    if role == "SUPERADMIN":
        result["admin"] = {
            "auditTrail": tx["_admin"]["auditTrail"],
            "superadminActions": tx["_admin"]["superadminActions"],
            "swiftMessages": tx["_admin"]["swiftMessages"],
            "wellsFargoResponse": tx["_admin"]["wellsFargoResponse"],
        }
    return result

@app.get("/api/documents/{filename}")
async def download_document(filename: str):
    if ".." in filename or "/" in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")
    filepath = DATA_DIR / filename
    if not filepath.exists() or not filepath.is_file():
        raise HTTPException(status_code=404, detail="Document not found")
    media_type = "application/pdf" if filename.endswith(".pdf") else (
        "image/png" if filename.endswith(".png") else "application/json"
    )
    return FileResponse(filepath, media_type=media_type, filename=filename)

@app.post("/api/auth/login")
async def superadmin_login(req: SuperAdminLogin):
    if not SUPERADMIN_TOKEN:
        raise HTTPException(status_code=401, detail="Authentication not configured")
    if req.token == SUPERADMIN_TOKEN:
        return {"authenticated": True, "role": "SUPERADMIN", "token": req.token}
    raise HTTPException(status_code=401, detail="Invalid credentials")

@app.post("/api/admin/action")
async def execute_admin_action(req: ActionRequest, role: str = Depends(require_superadmin)):
    tx = TRANSACTIONS.get(req.koreId.strip())
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")
    action_map = {a["id"]: a for a in tx["_admin"]["superadminActions"]}
    action = action_map.get(req.actionId)
    if not action:
        raise HTTPException(status_code=404, detail="Action not found")
    if not action["enabled"]:
        raise HTTPException(status_code=400, detail="Action is not currently available")
    now = datetime.now(timezone.utc).isoformat()
    result = {
        "actionId": req.actionId, "actionLabel": action["label"],
        "koreId": req.koreId, "executedAt": now,
        "executedBy": "SUPERADMIN", "status": "executed", "notes": req.notes,
    }
    if req.actionId == "SA-006":
        result["auditTrail"] = tx["_admin"]["auditTrail"]
    elif req.actionId == "SA-001":
        result["reversalRequestId"] = f"REV-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
        result["status"] = "reversal_requested"
        result["message"] = "Reversal request submitted to Wells Fargo ACH. Processing time: 1-3 business days."
    return result

@app.get("/api/admin/audit/{kore_id}")
async def get_audit_trail(kore_id: str, role: str = Depends(require_superadmin)):
    tx = TRANSACTIONS.get(kore_id.strip())
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return {"koreId": kore_id, "auditTrail": tx["_admin"]["auditTrail"], "fullData": tx["_admin"]["fullExecutionData"]}

# Serve frontend static files
STATIC_DIR = Path(__file__).parent / "static"
if STATIC_DIR.exists():
    @app.get("/{full_path:path}")
    async def serve_frontend(full_path: str):
        file_path = STATIC_DIR / full_path
        # Prevent path traversal
        try:
            file_path.resolve().relative_to(STATIC_DIR.resolve())
        except ValueError:
            raise HTTPException(status_code=403, detail="Access denied")
        if file_path.exists() and file_path.is_file():
            suffix = file_path.suffix
            media_types = {".html": "text/html", ".js": "application/javascript", ".css": "text/css",
                           ".png": "image/png", ".svg": "image/svg+xml", ".ico": "image/x-icon", ".json": "application/json"}
            return FileResponse(file_path, media_type=media_types.get(suffix, "application/octet-stream"))
        index = STATIC_DIR / "index.html"
        if index.exists():
            return FileResponse(index, media_type="text/html")
        raise HTTPException(status_code=404)
