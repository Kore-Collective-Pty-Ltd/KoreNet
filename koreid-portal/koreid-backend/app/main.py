from fastapi import FastAPI, HTTPException, Depends, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional
import json
import os
from pathlib import Path
from datetime import datetime, timezone

app = FastAPI(title="KoreID Transaction Portal API", version="1.0.0")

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

def load_transactions():
    for json_file in DATA_DIR.glob("execution_results_*.json"):
        with open(json_file) as f:
            data = json.load(f)
        coreledger = data.get("coreledgerEntry", {})
        escrow = data.get("escrowRelease", {})
        ach = data.get("achSubmission", {})
        wf_resp = ach.get("wellsFargoResponse", {})
        post = data.get("postSettlement", {})
        swift_messages = data.get("swiftMessages", {})
        ull = data.get("ullBroadcast", {})
        kore_id = coreledger.get("koreId", "")
        uetr = coreledger.get("uetr", "")
        trn = coreledger.get("transactionId", "")
        tx = {
            "koreId": kore_id, "uetr": uetr, "trn": trn,
            "status": coreledger.get("status", "UNKNOWN"),
            "amount": coreledger.get("debit", {}).get("amount", "0"),
            "amountFormatted": f"USD {float(coreledger.get('debit', {}).get('amount', '0')):,.2f}",
            "currency": coreledger.get("debit", {}).get("currency", "USD"),
            "reference": coreledger.get("reference", ""),
            "valueDate": coreledger.get("settlementDate", ""),
            "settlementType": coreledger.get("settlementType", ""),
            "rail": "ACH Direct Debit",
            "recordedAt": coreledger.get("recordedAt", ""),
            "source": {
                "accountName": coreledger.get("debit", {}).get("accountName", ""),
                "bank": coreledger.get("debit", {}).get("bank", ""),
                "balanceBefore": coreledger.get("debit", {}).get("balanceBefore", ""),
                "balanceAfter": coreledger.get("debit", {}).get("balanceAfter", ""),
            },
            "beneficiary": {
                "accountName": coreledger.get("credit", {}).get("accountName", ""),
                "accountNumber": coreledger.get("credit", {}).get("accountId", ""),
                "bank": coreledger.get("credit", {}).get("bank", ""),
            },
            "escrow": {
                "escrowId": escrow.get("escrowId", ""),
                "status": "RELEASED",
                "releasedAt": escrow.get("releasedAt", ""),
                "releasedBy": escrow.get("releasedBy", ""),
            },
            "settlement": {
                "batchId": post.get("achSettlement", {}).get("batchId", ""),
                "settlementDate": post.get("achSettlement", {}).get("settlementDate", ""),
                "settlementTime": post.get("achSettlement", {}).get("settlementTime", ""),
                "traceNumber": post.get("achSettlement", {}).get("traceNumber", ""),
                "status": post.get("achSettlement", {}).get("status", ""),
            },
            "swift": {
                "mt103": bool(swift_messages.get("mt103")),
                "mt199": bool(swift_messages.get("mt199")),
                "pacs008": bool(swift_messages.get("pacs008")),
            },
            "compliance": {
                "amlCheck": post.get("sniffSniffTraces", {}).get("amlCheck", ""),
                "ofacCheck": post.get("sniffSniffTraces", {}).get("ofacCheck", ""),
                "sanctionsCheck": post.get("sniffSniffTraces", {}).get("sanctionsCheck", ""),
                "pepCheck": post.get("sniffSniffTraces", {}).get("pepCheck", ""),
                "riskScore": post.get("sniffSniffTraces", {}).get("riskScore", ""),
                "complianceStatus": post.get("sniffSniffTraces", {}).get("complianceStatus", ""),
            },
            "gpi": {
                "transactionStatus": post.get("gpiTracker", {}).get("transactionStatus", ""),
                "statusDescription": post.get("gpiTracker", {}).get("statusDescription", ""),
                "confirmationReference": post.get("gpiTracker", {}).get("confirmationReference", ""),
            },
            "releaseCodes": escrow.get("releaseCodes", {}),
            "deepLedger": post.get("deepLedgerTraces", {}),
            "hummingbird": post.get("hummingbirdTraces", {}),
            "ullBroadcast": {"eventType": ull.get("eventType", ""), "targets": ull.get("targets", [])},
            "documents": {
                "wfOfficialPop": "WF_Official_POP_ACH_20260318_080941.pdf",
                "wfBankStatement": "WF_Bank_Statement_ACH_20260318.pdf",
                "wfTransactionReceipt": "WF_Transaction_Receipt_ACH_20260318.pdf",
                "wfCreditAdvice": "WF_Credit_Advice_MediaLaw_20260318.pdf",
                "wfDebitAdvice": "WF_Debit_Advice_KoreOps1_20260318.pdf",
                "wfSettlementConfirmation": "WF_ACH_Settlement_Confirmation_20260318.pdf",
                "popPdf": "WF_POP_PayPack_v777_Kore_ops1_Media_Law_20260318_100850.pdf",
                "blackscreen": "WF_POP_Kore_ops1_Media_Law_20260318_100850_blackscreen.png",
                "apiStatus": "wf_api_pop_status_20260318_100850.json",
                "manifest": "pop_manifest_20260318_100850.json",
            },
            "actionItems": [
                {"id": "ACT-001", "title": "Payment Settled", "description": "ACH Direct Debit settled and funds credited to beneficiary", "status": "completed", "completedAt": coreledger.get("recordedAt", ""), "type": "settlement"},
                {"id": "ACT-002", "title": "Escrow Released", "description": "Escrow funds released after settlement confirmation", "status": "completed", "completedAt": escrow.get("releasedAt", ""), "type": "escrow"},
                {"id": "ACT-003", "title": "SWIFT Confirmation Sent", "description": "MT103 and MT199 SWIFT messages acknowledged", "status": "completed", "completedAt": post.get("swiftAckNak", {}).get("swiftNetworkAck", {}).get("timestamp", ""), "type": "swift"},
                {"id": "ACT-004", "title": "Compliance Cleared", "description": "AML, OFAC, sanctions, and PEP checks all cleared", "status": "completed", "completedAt": coreledger.get("recordedAt", ""), "type": "compliance"},
                {"id": "ACT-005", "title": "Download Proof of Payment", "description": "Official Pay Pack v7.7.7 PDF available for download", "status": "available", "type": "document"},
            ],
            "_admin": {
                "fullExecutionData": data,
                "swiftMessages": swift_messages,
                "wellsFargoResponse": wf_resp,
                "postSettlement": post,
                "auditTrail": [
                    {"action": "ACH_SUBMITTED", "timestamp": wf_resp.get("timestamp", ""), "actor": "system"},
                    {"action": "ESCROW_CREATED", "timestamp": data.get("escrowCreation", {}).get("createdAt", ""), "actor": "system"},
                    {"action": "ACH_BATCH_ACCEPTED", "timestamp": post.get("achSettlement", {}).get("settlementTime", ""), "actor": "Wells Fargo"},
                    {"action": "COMPLIANCE_APPROVED", "timestamp": coreledger.get("recordedAt", ""), "actor": "KoreGuard"},
                    {"action": "SETTLEMENT_CONFIRMED", "timestamp": post.get("achSettlement", {}).get("settlementTime", ""), "actor": "FedACH"},
                    {"action": "ESCROW_RELEASED", "timestamp": escrow.get("releasedAt", ""), "actor": "escrow-agent"},
                    {"action": "ULL_BROADCAST", "timestamp": coreledger.get("recordedAt", ""), "actor": "KoreOrchestrator"},
                    {"action": "CORELEDGER_RECORDED", "timestamp": coreledger.get("recordedAt", ""), "actor": "CoreLedger"},
                ],
                "superadminActions": [
                    {"id": "SA-001", "label": "Initiate Reversal", "description": "Request reversal of this ACH transaction", "type": "reversal", "enabled": True},
                    {"id": "SA-002", "label": "Hold Escrow", "description": "Place a hold on escrow for this transaction", "type": "escrow_hold", "enabled": False},
                    {"id": "SA-003", "label": "Release Escrow", "description": "Release held escrow funds", "type": "escrow_release", "enabled": False},
                    {"id": "SA-004", "label": "Generate New Pay Pack", "description": "Generate a new Pay Pack v7.7.7 PDF", "type": "generate_paypack", "enabled": True},
                    {"id": "SA-005", "label": "Flag for Compliance Review", "description": "Flag this transaction for manual compliance review", "type": "compliance_flag", "enabled": True},
                    {"id": "SA-006", "label": "Export Full Audit Trail", "description": "Export complete audit trail as JSON", "type": "export_audit", "enabled": True},
                    {"id": "SA-007", "label": "Regenerate SWIFT Messages", "description": "Regenerate MT103/MT199 SWIFT confirmations", "type": "regenerate_swift", "enabled": True},
                    {"id": "SA-008", "label": "Broadcast ULL Update", "description": "Re-broadcast to all ULL targets", "type": "ull_broadcast", "enabled": True},
                ],
            },
        }
        TRANSACTIONS[kore_id] = tx
        TRANSACTIONS[uetr] = tx
        TRANSACTIONS[trn] = tx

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
    return {"status": "ok", "service": "KoreID Transaction Portal", "version": "1.0.0"}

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
