"""
4ONE7 BankBridge - live API retrieval (fail-closed).

Role-correct documents per bank side:
  Sender (FNB ordering): MT900, MT950, outbound payment confirmation, POP, pain.001/002, pacs.008
  Receiver (Lloyds beneficiary): MT910, MT950, inbound settlement confirmation, pacs.002

Retrieval order (prefer full role-correct bilateral pack):
  1. unified-bilateral/retrieve
  2. sovereign-stack/full-retrieve
  3. core-bank-documents/bilateral-retrieve
  4. Explicit per-endpoint calls (when FOURONE7_ALLOW_EXPLICIT_BANK_DOCS=1)
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from korenet_infrastructure.sovereign._evidence import SovereignEvidenceError

logger = logging.getLogger("KoreNet.Sovereign.FourOne7BankBridge")

SENDER_NAME = "Kore Collective Treasury"
SENDER_ACCOUNT = "KORE-FNB-TREASURY-ZAR-001"
BENEFICIARY_NAME = "Lloyds Beneficiary Corridor"
BENEFICIARY_ACCOUNT = "KORE-LLOYDS-NOSTRO-EUR-001"

RETRIEVAL_MODE_LIVE_STACK = "LIVE_SOVEREIGN_STACK_API"
RETRIEVAL_MODE_LIVE_CORE = "LIVE_BANKBRIDGE_CORE_API"
RETRIEVAL_MODE_LIVE_EXPLICIT = "LIVE_BANKBRIDGE_EXPLICIT_API"
RETRIEVAL_MODE_LIVE_BILATERAL = "LIVE_BANKBRIDGE_API"

SENDER_CORE_DOCUMENT_TYPES = [
    "mt900Confirmation",
    "mt950Statement",
    "outboundPaymentConfirmation",
    "statementExtract",
]

RECEIVER_CORE_DOCUMENT_TYPES = [
    "mt910Confirmation",
    "mt950Statement",
    "inboundSettlementConfirmation",
    "statementExtract",
]

# Backward-compatible alias (union of both sides' core types)
CORE_BANK_DOCUMENT_TYPES = list(
    dict.fromkeys(SENDER_CORE_DOCUMENT_TYPES + RECEIVER_CORE_DOCUMENT_TYPES)
)

SENDER_ENDPOINTS: List[Tuple[str, str]] = [
    ("mt900Confirmation", "/BankBridge/mt900/retrieve"),
    ("mt950Statement", "/BankBridge/mt950/retrieve"),
    ("outboundPaymentConfirmation", "/BankBridge/settlement-confirmation/retrieve"),
    ("statementExtract", "/BankBridge/statement-extract/retrieve"),
    ("proofOfPayment", "/BankBridge/pop/retrieve"),
    ("pain001Initiation", "/BankBridge/pain001/retrieve"),
    ("pain002Status", "/BankBridge/pain002/retrieve"),
    ("pacs008Instruction", "/BankBridge/pacs008/retrieve"),
]

RECEIVER_ENDPOINTS: List[Tuple[str, str]] = [
    ("mt910Confirmation", "/BankBridge/mt910/retrieve"),
    ("mt950Statement", "/BankBridge/mt950/retrieve"),
    ("inboundSettlementConfirmation", "/BankBridge/settlement-confirmation/retrieve"),
    ("statementExtract", "/BankBridge/statement-extract/retrieve"),
    ("pacs002Status", "/BankBridge/pacs002/retrieve"),
]

DOCUMENT_TYPES = list(
    dict.fromkeys(
        [
            *SENDER_CORE_DOCUMENT_TYPES,
            *RECEIVER_CORE_DOCUMENT_TYPES,
            "proofOfPayment",
            "mt103Confirmation",
            "ackReply",
            "pain001Initiation",
            "pain002Status",
            "pacs008Instruction",
            "pacs002Status",
            # legacy keys (deprecated)
            "settlementConfirmation",
            "mt910Confirmation",
        ]
    )
)


class SovereignStackError(SovereignEvidenceError):
    """BankBridge sovereign stack retrieval failed (fail-closed)."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _local_authority_seal(kore_id: str, uetr: str) -> Dict[str, Any]:
    import hashlib

    seal_id = f"SOV-4ONE7-{uuid.uuid4().hex[:12].upper()}"
    seal_hash = hashlib.sha512(f"SOVEREIGN-4ONE7:{kore_id}:{uetr}:{seal_id}".encode()).hexdigest()
    return {
        "seal_id": seal_id,
        "authority": "KoreNet Sovereign Authority",
        "entity": "Kore Collective Pty Ltd",
        "status": "STAMPED_AND_SEALED",
        "seal_hash": seal_hash,
        "timestamp": _utc_now(),
        "lickVersion": "V6",
        "quantumHandshake": "QU.E.S.T-v1.0.0",
    }


def build_bank_bridge_payload(
    *,
    kore_id: str,
    uetr: str,
    amount_eur: float,
    currency: str,
    sender_bic: str,
    receiver_bic: str,
    sender_account: str = SENDER_ACCOUNT,
    beneficiary_account: str = BENEFICIARY_ACCOUNT,
) -> Dict[str, Any]:
    uetr_dashed = uetr if "-" in uetr else (
        f"{uetr[:8]}-{uetr[8:12]}-{uetr[12:16]}-{uetr[16:20]}-{uetr[20:32]}"
    )
    return {
        "koreId": kore_id,
        "uetr": uetr_dashed,
        "transactionRef": kore_id,
        "amount": f"{amount_eur:.2f}",
        "currency": currency,
        "valueDate": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "beneficiaryName": BENEFICIARY_NAME,
        "beneficiaryAccount": beneficiary_account,
        "beneficiaryAccountNumber": beneficiary_account,
        "senderName": SENDER_NAME,
        "senderAccount": sender_account,
        "senderAccountNumber": sender_account,
        "senderBic": sender_bic,
        "receiverBic": receiver_bic,
        "bankOfficer": "KORENET TREASURY OPERATIONS",
        "reference": f"4ONE7-EUR-CORRIDOR-{kore_id}",
        "settlementType": "SWIFT TARGET2 / ISO 20022 PAIN-PACS",
        "balanceBefore": "",
        "balanceAfter": "",
        "amountInWords": f"EUR {amount_eur:,.2f}",
    }


def _bank_bridge_post(
    path: str,
    payload: Dict[str, Any],
    env: Dict[str, str],
    correlation_id: str,
    phase: str,
    lick_key: Optional[bytes] = None,
) -> Dict[str, Any]:
    from execute_fnb_dossantos_300k_zar_system_ledger_deposit_production import api_post  # noqa: WPS433

    if lick_key is None:
        from kore_lick_key_shim import fetch_lick_hmac_key_from_azure  # noqa: WPS433

        lick_key = fetch_lick_hmac_key_from_azure()
    if not lick_key:
        raise SovereignStackError(
            "LICK HMAC key unavailable - cannot call BankBridge (fail-closed). "
            "Set KORE_LICK_HMAC_KEY or configure Azure Key Vault."
        )

    extra = {
        "X-Correlation-Id": correlation_id,
        "X-Sovereign-Mode": "FULL",
        "X-Quantum-Handshake-Complete": "true",
        "x-omnivision": "active",
        "x-krpt-route": "4one7-sovereign-stack",
    }
    status, body = api_post(
        path,
        payload,
        phase,
        lick_key=lick_key,
        use_lick=True,
        require_ok=False,
        extra_headers=extra,
    )
    if body.get("error"):
        raise SovereignStackError(
            f"BankBridge {path} failed: {body.get('error')} (HTTP {status})"
        )
    if status >= 400:
        raise SovereignStackError(f"BankBridge {path} HTTP {status}: {body}")
    if not body.get("success", True) and path.endswith("/retrieve"):
        raise SovereignStackError(f"BankBridge {path} returned success=false: {body}")
    return body


def _validate_core_documents(unified: Dict[str, Any]) -> None:
    """Fail-closed: role-correct core docs must exist per bank side."""
    missing: List[str] = []
    side_specs = (
        ("senderBank", "sender", SENDER_CORE_DOCUMENT_TYPES),
        ("receiverBank", "receiver", RECEIVER_CORE_DOCUMENT_TYPES),
    )
    for side_key, label, required in side_specs:
        side = unified.get(side_key) or {}
        docs = side.get("documents") or {}
        for doc_type in required:
            doc = docs.get(doc_type)
            if not isinstance(doc, dict) or not doc.get("success", True):
                missing.append(f"{label}.{doc_type}")
    if missing:
        raise SovereignStackError(
            "Role-correct core bank documents incomplete: "
            + ", ".join(missing)
        )


def _validate_role_correct_iso(unified: Dict[str, Any]) -> None:
    """Ensure ISO messages are on the correct bank side."""
    sender_docs = (unified.get("senderBank") or {}).get("documents") or {}
    receiver_docs = (unified.get("receiverBank") or {}).get("documents") or {}
    required_sender_iso = ("pain001Initiation", "pain002Status", "pacs008Instruction")
    required_receiver_iso = ("pacs002Status",)
    missing: List[str] = []
    for key in required_sender_iso:
        doc = sender_docs.get(key)
        if not isinstance(doc, dict) or not doc.get("success", True):
            missing.append(f"sender.{key}")
    for key in required_receiver_iso:
        doc = receiver_docs.get(key)
        if not isinstance(doc, dict) or not doc.get("success", True):
            missing.append(f"receiver.{key}")
    if missing and unified.get("retrievalMode") == RETRIEVAL_MODE_LIVE_BILATERAL:
        raise SovereignStackError(
            "Full bilateral ISO retrieval incomplete: " + ", ".join(missing)
        )


def retrieve_core_documents_explicit(
    payload: Dict[str, Any],
    env: Dict[str, str],
    correlation_id: str,
    lick_key: Optional[bytes] = None,
) -> Dict[str, Any]:
    """Call role-correct endpoints per side."""
    sides: Dict[str, Any] = {}
    for side, endpoints in (("sender", SENDER_ENDPOINTS), ("receiver", RECEIVER_ENDPOINTS)):
        side_payload = {**payload, "bankSide": side}
        docs: Dict[str, Any] = {}
        for doc_key, path in endpoints:
            docs[doc_key] = _bank_bridge_post(
                path,
                side_payload,
                env,
                correlation_id,
                f"4one7_{side}_{doc_key}",
                lick_key=lick_key,
            )
        profile_bic = payload.get("senderBic") if side == "sender" else payload.get("receiverBic")
        sides[f"{side}Bank"] = {
            "bankSide": side,
            "bankConnector": _profile_connector(profile_bic or ""),
            "documents": docs,
        }

    pack_id = f"CORE-{uuid.uuid4().hex[:8].upper()}"
    return {
        "success": True,
        "documentType": "CORE_BANK_DOCUMENTS_BILATERAL_PACK",
        "unifiedPackId": pack_id,
        "corePackId": pack_id,
        "uetr": payload.get("uetr"),
        "koreId": payload.get("koreId"),
        "retrievalMode": RETRIEVAL_MODE_LIVE_EXPLICIT,
        "senderCoreDocumentTypes": SENDER_CORE_DOCUMENT_TYPES,
        "receiverCoreDocumentTypes": RECEIVER_CORE_DOCUMENT_TYPES,
        "sovereignStack": {
            "lickVersion": "V6",
            "quantumHandshake": "QU.E.S.T-v1.0.0",
            "authority": "KoreNet Sovereign Authority",
            "status": "STAMPED_AND_SEALED",
        },
        "senderBank": sides["senderBank"],
        "receiverBank": sides["receiverBank"],
        "issuedAt": _utc_now(),
        "service": "BankBridge",
    }


def _profile_connector(bic: str) -> str:
    key = (bic or "").upper()
    if "FIRNZAJ" in key or key == "FNB":
        return "FNB-SA-ZA"
    if "LOYDGB" in key or "LOYDS" in key:
        return "LLOYDS-UK-EU"
    return "CORRESPONDENT-GENERIC"


def retrieve_pain001_initiation_xml(
    payload: Dict[str, Any],
    env: Dict[str, str],
    correlation_id: str,
    bank_side: str = "sender",
    lick_key: Optional[bytes] = None,
) -> Tuple[str, Dict[str, Any]]:
    """Live pain.001 from BankBridge (no local XML stub)."""
    side_payload = {**payload, "bankSide": bank_side}
    body = _bank_bridge_post(
        "/BankBridge/pain001/retrieve",
        side_payload,
        env,
        correlation_id,
        f"4one7_pain001_{bank_side}",
        lick_key=lick_key,
    )
    xml = (
        body.get("iso20022Xml")
        or body.get("isoXml")
        or (body.get("pain001Initiation") or {}).get("iso20022Xml")
    )
    if not xml or not str(xml).strip():
        raise SovereignStackError(
            f"BankBridge pain001/retrieve returned no iso20022Xml for side={bank_side}"
        )
    return str(xml).strip(), body


def retrieve_full_sovereign_stack(
    payload: Dict[str, Any],
    env: Dict[str, str],
    correlation_id: str,
    lick_key: Optional[bytes] = None,
) -> Dict[str, Any]:
    """
    Live retrieval: prefer unified-bilateral (full role-correct pack), then sovereign stack.

    Does not use LIVE_BANKBRIDGE_EXPLICIT_API unless FOURONE7_ALLOW_EXPLICIT_BANK_DOCS=1.
    """
    if env.get("BANK_BRIDGE_OFFLINE", "").strip().lower() in ("1", "true", "yes"):
        raise SovereignStackError(
            "BANK_BRIDGE_OFFLINE is set - live BankBridge required (fail-closed)"
        )

    require_full_bilateral = env.get("FOURONE7_REQUIRE_FULL_BILATERAL", "1").strip().lower() in (
        "1",
        "true",
        "yes",
    )
    require_stack = env.get("FOURONE7_REQUIRE_SOVEREIGN_STACK", "").strip().lower() in (
        "1",
        "true",
        "yes",
    )

    attempts: List[Tuple[str, str]] = [
        ("/BankBridge/unified-bilateral/retrieve", RETRIEVAL_MODE_LIVE_BILATERAL),
        ("/BankBridge/sovereign-stack/full-retrieve", RETRIEVAL_MODE_LIVE_STACK),
        ("/BankBridge/core-bank-documents/bilateral-retrieve", RETRIEVAL_MODE_LIVE_CORE),
    ]
    if require_stack:
        attempts = [
            ("/BankBridge/sovereign-stack/full-retrieve", RETRIEVAL_MODE_LIVE_STACK),
            ("/BankBridge/unified-bilateral/retrieve", RETRIEVAL_MODE_LIVE_BILATERAL),
            ("/BankBridge/core-bank-documents/bilateral-retrieve", RETRIEVAL_MODE_LIVE_CORE),
        ]

    last_error: Optional[Exception] = None
    stack_error: Optional[Exception] = None
    bilateral_error: Optional[Exception] = None

    for path, mode in attempts:
        try:
            body = _bank_bridge_post(
                path, payload, env, correlation_id, f"4one7_{path.split('/')[-1]}", lick_key=lick_key
            )
            body.setdefault("retrievalMode", mode)
            _validate_core_documents(body)
            if mode == RETRIEVAL_MODE_LIVE_BILATERAL:
                _validate_role_correct_iso(body)
            if require_full_bilateral and mode not in (
                RETRIEVAL_MODE_LIVE_BILATERAL,
                RETRIEVAL_MODE_LIVE_STACK,
            ):
                logger.warning(
                    "BankBridge fell back to %s; FOURONE7_REQUIRE_FULL_BILATERAL=1 prefers unified/stack",
                    mode,
                )
            return body
        except SovereignStackError as exc:
            last_error = exc
            if mode == RETRIEVAL_MODE_LIVE_STACK:
                stack_error = exc
            if mode == RETRIEVAL_MODE_LIVE_BILATERAL:
                bilateral_error = exc
            logger.warning("BankBridge %s failed: %s", path, exc)

    allow_explicit = env.get("FOURONE7_ALLOW_EXPLICIT_BANK_DOCS", "").strip().lower() in (
        "1",
        "true",
        "yes",
    )
    if allow_explicit:
        try:
            body = retrieve_core_documents_explicit(payload, env, correlation_id, lick_key=lick_key)
            _validate_core_documents(body)
            return body
        except SovereignStackError as exc:
            last_error = exc
        except Exception as exc:
            last_error = exc

    if require_full_bilateral and bilateral_error is not None:
        raise SovereignStackError(
            f"Full bilateral retrieval required but failed: {bilateral_error}"
        ) from bilateral_error
    if require_stack and stack_error is not None:
        raise SovereignStackError(
            f"Sovereign stack retrieval required but failed: {stack_error}"
        ) from stack_error

    raise SovereignStackError(
        f"All BankBridge retrieval paths failed. Last error: {last_error}"
    )


def format_bank_document_txt(doc_type: str, data: Dict[str, Any], local_seal: Dict[str, Any]) -> str:
    api_seal = (data.get("sovereignSeal") or {}).get("sealId", "")
    sender_acct = (
        data.get("senderAccountNumber")
        or data.get("senderAccount")
        or data.get("debtorAccount")
        or data.get("orderingAccount")
        or ""
    )
    receiver_acct = (
        data.get("beneficiaryAccountNumber")
        or data.get("beneficiaryAccount")
        or data.get("creditorAccount")
        or data.get("accountId")
        or data.get("perspectiveAccount")
        or ""
    )
    lines = [
        "=" * 78,
        f"{doc_type.upper()} - BANK BRIDGE (BRANDED STAMPED SEALED)",
        "=" * 78,
        f"Document ID   : {data.get('documentId', '')}",
        f"Message Type  : {data.get('messageType', '')}",
        f"Bank Side     : {data.get('bankSide', '')}",
        f"KoreID        : {data.get('koreId', '')}",
        f"UETR          : {data.get('uetr', '')}",
    ]
    if sender_acct:
        lines.append(f"From Account  : {sender_acct}")
    if receiver_acct:
        lines.append(f"To Account    : {receiver_acct}")
    lines.extend([
        f"Issued By     : {data.get('issuedBy', data.get('bankName', ''))}",
        f"Bank Stamp    : {data.get('bankStamp', '')}",
        f"Connector     : {data.get('bankConnector', '')}",
        f"Status        : {data.get('status', data.get('groupStatus', ''))}",
        f"Issued At     : {data.get('issuedAt', '')}",
    ])
    if data.get("entryDirection"):
        lines.append(f"Entry Dir     : {data['entryDirection']}")
    if data.get("creditAmount"):
        lines.append(f"Credit        : {data.get('currency', '')} {data['creditAmount']}")
    if data.get("debitAmount") and data.get("debitAmount") != "0.00":
        lines.append(f"Debit         : {data.get('currency', '')} {data['debitAmount']}")
    if data.get("messageType") == "MT950" and data.get("swiftFinBlock"):
        lines.extend(["-" * 78, "SWIFT FIN (MT950):", data["swiftFinBlock"]])
    if data.get("confirmationType"):
        lines.append(f"Confirmation  : {data['confirmationType']}")
        lines.append(f"Settlement    : {data.get('settlementMethod', '')}")
    if data.get("statementLineDescription"):
        lines.append(f"Stmt Line     : {data['statementLineDescription']}")
    if data.get("statementNumber"):
        lines.append(f"Statement No  : {data['statementNumber']}")
    lines.extend(
        [
            "-" * 78,
            "SOVEREIGN STACK - STAMPED AND SEALED",
            f"Local Seal ID : {local_seal.get('seal_id', '')}",
            f"API Seal      : {api_seal}",
            "=" * 78,
        ]
    )
    return "\n".join(lines) + "\n"


def persist_unified_bilateral_pack(
    pack_dir: Path,
    unified: Dict[str, Any],
    correlation_id: str,
) -> Dict[str, Any]:
    root = pack_dir / "bank_documents"
    core_root = root / "core"
    local_seal = _local_authority_seal(unified.get("koreId", ""), unified.get("uetr", ""))
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    file_index: Dict[str, Any] = {
        "correlationId": correlation_id,
        "retrievalMode": unified.get("retrievalMode"),
        "senderCoreDocumentTypes": SENDER_CORE_DOCUMENT_TYPES,
        "receiverCoreDocumentTypes": RECEIVER_CORE_DOCUMENT_TYPES,
        "coreDocumentTypes": CORE_BANK_DOCUMENT_TYPES,
        "documentTypes": DOCUMENT_TYPES,
        "sides": {},
        "coreSides": {},
    }

    root.mkdir(parents=True, exist_ok=True)
    core_root.mkdir(parents=True, exist_ok=True)

    stack_exec = unified.get("sovereignStackExecution")
    if stack_exec:
        (root / f"SOVEREIGN_STACK_EXECUTION_{ts}.json").write_text(
            json.dumps(stack_exec, indent=2), encoding="utf-8"
        )
        file_index["sovereignStackExecution"] = f"SOVEREIGN_STACK_EXECUTION_{ts}.json"

    for side_key, folder in (("senderBank", "sender"), ("receiverBank", "receiver")):
        side_data = unified.get(side_key) or {}
        side_dir = root / folder
        core_dir = core_root / folder
        side_dir.mkdir(parents=True, exist_ok=True)
        core_dir.mkdir(parents=True, exist_ok=True)
        docs = side_data.get("documents") or {}
        side_files: Dict[str, str] = {}
        core_files: Dict[str, str] = {}

        for doc_key, doc in docs.items():
            if not isinstance(doc, dict) or not doc.get("success", True):
                continue
            slug = (
                doc_key.replace("Confirmation", "_confirm")
                .replace("Statement", "_stmt")
                .replace("Status", "_status")
            )
            json_name = f"{folder}_{slug}_{ts}.json"
            txt_name = f"{folder}_{slug}_STAMPED_SEALED_{ts}.txt"
            title = doc.get("documentType", doc_key)
            txt_content = format_bank_document_txt(title, doc, local_seal)
            (side_dir / json_name).write_text(json.dumps(doc, indent=2), encoding="utf-8")
            (side_dir / txt_name).write_text(txt_content, encoding="utf-8")
            side_files[doc_key] = {"json": json_name, "txt": txt_name}
            core_types = SENDER_CORE_DOCUMENT_TYPES if folder == "sender" else RECEIVER_CORE_DOCUMENT_TYPES
            if doc_key in core_types:
                (core_dir / json_name).write_text(json.dumps(doc, indent=2), encoding="utf-8")
                (core_dir / txt_name).write_text(txt_content, encoding="utf-8")
                core_files[doc_key] = {"json": json_name, "txt": txt_name}

        file_index["sides"][folder] = side_files
        file_index["coreSides"][folder] = core_files

    (root / f"UNIFIED_BILATERAL_{ts}.json").write_text(json.dumps(unified, indent=2), encoding="utf-8")
    (core_root / f"CORE_BANK_DOCUMENT_PACK_{ts}.json").write_text(
        json.dumps(
            {
                "corePackId": unified.get("corePackId", unified.get("unifiedPackId")),
                "senderCoreDocumentTypes": SENDER_CORE_DOCUMENT_TYPES,
                "receiverCoreDocumentTypes": RECEIVER_CORE_DOCUMENT_TYPES,
                "senderBank": {
                    k: unified.get("senderBank", {}).get("documents", {}).get(k)
                    for k in SENDER_CORE_DOCUMENT_TYPES
                },
                "receiverBank": {
                    k: unified.get("receiverBank", {}).get("documents", {}).get(k)
                    for k in RECEIVER_CORE_DOCUMENT_TYPES
                },
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (root / f"SOVEREIGN_LOCAL_SEAL_{ts}.json").write_text(json.dumps(local_seal, indent=2), encoding="utf-8")
    file_index["unifiedJson"] = f"UNIFIED_BILATERAL_{ts}.json"
    file_index["corePackJson"] = f"core/CORE_BANK_DOCUMENT_PACK_{ts}.json"
    file_index["localSeal"] = f"SOVEREIGN_LOCAL_SEAL_{ts}.json"
    file_index["unifiedPackId"] = unified.get("unifiedPackId")
    file_index["corePackId"] = unified.get("corePackId", unified.get("unifiedPackId"))
    file_index["retrievedAtUtc"] = _utc_now()
    (root / f"BILATERAL_INDEX_{ts}.json").write_text(json.dumps(file_index, indent=2), encoding="utf-8")

    try:
        from korenet_infrastructure.sovereign.fourone7_bank_document_pdfs import (  # noqa: WPS433
            generate_pdfs_from_bilateral_index,
        )

        pdf_summary = generate_pdfs_from_bilateral_index(root)
        if pdf_summary.get("pdfs"):
            file_index["pdfGeneration"] = {
                "pdfDir": pdf_summary.get("pdf_dir"),
                "count": pdf_summary.get("count"),
            }
            (root / f"BILATERAL_INDEX_{ts}.json").write_text(
                json.dumps(file_index, indent=2), encoding="utf-8"
            )
    except Exception as exc:
        logger.warning("Bank document PDF generation skipped: %s", exc)

    return file_index


def load_document_from_index(
    pack_dir: Path,
    index: Dict[str, Any],
    side: str,
    doc_key: str,
) -> Optional[Dict[str, Any]]:
    """Load a persisted bank document JSON from bilateral index."""
    side_files = (index.get("sides") or {}).get(side) or {}
    meta = side_files.get(doc_key)
    if not isinstance(meta, dict):
        return None
    json_name = meta.get("json")
    if not json_name:
        return None
    path = pack_dir / "bank_documents" / side / json_name
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def extract_retrieved_iso_evidence(
    pack_dir: Path,
    index: Dict[str, Any],
) -> Dict[str, Any]:
    """Build ISO ACK evidence from retrieved BankBridge documents (not sovereign-auto)."""
    pain001 = load_document_from_index(pack_dir, index, "sender", "pain001Initiation")
    pain002 = load_document_from_index(pack_dir, index, "sender", "pain002Status")
    pacs008 = load_document_from_index(pack_dir, index, "sender", "pacs008Instruction")
    pacs002 = load_document_from_index(pack_dir, index, "receiver", "pacs002Status")
    outbound = load_document_from_index(pack_dir, index, "sender", "outboundPaymentConfirmation")
    inbound = load_document_from_index(pack_dir, index, "receiver", "inboundSettlementConfirmation")
    return {
        "pain001": pain001,
        "pain002": pain002,
        "pacs008": pacs008,
        "pacs002": pacs002,
        "outboundPaymentConfirmation": outbound,
        "inboundSettlementConfirmation": inbound,
        "retrievalSource": "BANKBRIDGE_RETRIEVE",
    }


def settlement_ack_complete(iso_evidence: Dict[str, Any]) -> bool:
    """True when retrieved receiver pacs.002 reports ACCC settlement complete."""
    pacs002 = iso_evidence.get("pacs002") or {}
    group = str(pacs002.get("groupStatus") or pacs002.get("transactionStatus") or "").upper()
    return group == "ACCC"


def retrieve_and_persist_bilateral(
    pack_dir: Path,
    payload: Dict[str, Any],
    env: Dict[str, str],
    correlation_id: str,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Live sovereign stack only - raises SovereignStackError on failure."""
    unified = retrieve_full_sovereign_stack(payload, env, correlation_id)
    index = persist_unified_bilateral_pack(pack_dir, unified, correlation_id)
    return unified, index
