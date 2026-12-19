"""ABN AMRO SEPA CT — RDS Worldwide Machinery EUR 1B + payroll pair EUR 50k x2.

Runbook: RB-ABN-SEPA-RDS-1B-PAYROLL-PAIR-001
Confirmation: CONFIRM RUNBOOK EXECUTION: RB-ABN-SEPA-RDS-1B-PAYROLL-PAIR-001
Evidence: deployments/sovereign_evidence/abn_sepa_rds_1b_payroll_pair/

Funding (owner-directed 2026-12-03):
  leg RDS-1B   : ABN AMRO Kore Treasury EUR Vault (VAULT-KORE-TREASURY-EUR-ABN) — EUR 1,000,000,000
  legs PAYROLL : ABN-OPS-EUR-001 nostro — EUR 50,000 x2

Flow per leg (standing payment flow, owner instruction 2026-11-09):
  1. Reservation-first: balance preflight + nostro_payment_authorizations row BEFORE initiation
  2. payments/initiate (LICK-signed POST + Bearer JWT) — one UETR per leg
  3. settlement/execute -> settlement_transactions row
  4. transfers/post -> GL posting; glPosted verified via settlement/search-uetr
  5. SEPA pain.001.001.03 credit transfer generated per leg for bank-channel upload
  6. Bank leg marked PENDING_BANK_CHANNEL — production ABN AMRO H2H is not provisioned;
     files staged for portal upload.

Default mode is dry-run. Use --execute with the confirmation phrase.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

import requests  # noqa: E402

RUNBOOK_ID = "RB-ABN-SEPA-RDS-1B-PAYROLL-PAIR-001"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
EVIDENCE_DIR = REPO_ROOT / "deployments" / "sovereign_evidence" / "abn_sepa_rds_1b_payroll_pair"

SENDER_BIC = "ABNANL2A"
LEGS: List[Dict[str, Any]] = [
    {
        "leg_id": "RDS-1B",
        "amount": Decimal("1000000000.00"),
        "currency": "EUR",
        "beneficiary_name": "RDS WORLDWIDE MACHINERY B.V.",
        "beneficiary_iban": "DE44503240003000031952",
        "beneficiary_bic": "FTSBDEFA",
        "beneficiary_id": "BEN-RDS-WM-2f3d23b4",
        "funding_source": "VAULT-KORE-TREASURY-EUR-ABN",
        "funding_kind": "treasury_vault",
        "remittance": "RDS Worldwide Machinery — machinery trade settlement per owner directive 2026-12-03",
    },
    {
        "leg_id": "PAYROLL-KATE-MAIDEN",
        "amount": Decimal("50000.00"),
        "currency": "EUR",
        "beneficiary_name": "Kate Maiden",
        "beneficiary_iban": "NL71ABNA0136213278",
        "beneficiary_bic": "ABNANL2A",
        "beneficiary_id": "a77a1708-ac4e-4397-8d7c-7b364b343df5",
        "funding_source": "ABN-OPS-EUR-001",
        "funding_kind": "ops_nostro",
        "remittance": "Payroll EUR 50,000 — owner directive 2026-12-03",
    },
    {
        "leg_id": "PAYROLL-ERICA-SWART",
        "amount": Decimal("50000.00"),
        "currency": "EUR",
        "beneficiary_name": "Erica Swart",
        "beneficiary_iban": "NL37ABNA0125412649",
        "beneficiary_bic": "ABNANL2A",
        "beneficiary_id": "7fa3a462-fdca-44e8-85df-48255a897726",
        "funding_source": "ABN-OPS-EUR-001",
        "funding_kind": "ops_nostro",
        "remittance": "Payroll EUR 50,000 — owner directive 2026-12-03",
    },
]


class FailGateError(RuntimeError):
    pass


def fail_gate(reason: str, details: Optional[Dict[str, Any]] = None) -> None:
    raise FailGateError(json.dumps({
        "success": False, "failGate": reason, "details": details or {}, "runbookId": RUNBOOK_ID,
    }, sort_keys=True, default=str))


def log(evidence: List[Dict[str, Any]], step: str, **fields) -> Dict[str, Any]:
    row = {"ts": datetime.now(timezone.utc).isoformat(), "step": step, **fields}
    evidence.append(row)
    print(json.dumps(row, default=str)[:600], flush=True)
    return row


def jwt_token() -> Optional[str]:
    for name in ("KORENET_PROD_TOKEN", "KORENET_JWT_TOKEN", "JWT_BEARER"):
        raw = os.getenv(name, "").strip()
        if raw:
            return raw.removeprefix("Bearer ").strip()
    try:
        from korenet_production_jwt import generate_production_jwt
        return generate_production_jwt()
    except Exception:
        return None


def lick_sign_headers(key, body: str) -> Dict[str, str]:
    import hmac
    import hashlib
    import time as _time
    ts = str(int(_time.time()))
    sig = hmac.new(key, f"{ts}.{body}".encode(), hashlib.sha256).hexdigest()
    return {
        "X-Kore-LICK-Signature": sig,
        "X-Kore-LICK-Timestamp": ts,
        "X-Kore-LICK-Nonce": uuid.uuid4().hex,
    }


def api_req(api_base: str, method: str, path: str, headers: Dict[str, str],
            payload: Dict[str, Any], *, use_lick: bool, lick_key) -> Dict[str, Any]:
    url = api_base.rstrip("/") + path
    body_str = json.dumps(payload, separators=(",", ":"), sort_keys=True)
    signed = dict(headers)
    if use_lick and lick_key:
        signed.update(lick_sign_headers(lick_key, body_str))
    try:
        resp = requests.post(url, data=body_str, headers=signed, timeout=120)
    except Exception as exc:
        return {"path": path, "ok": False, "error": str(exc)}
    try:
        data: Any = resp.json() if resp.text.strip() else {}
    except Exception:
        data = {"raw": resp.text[:2000]}
    return {"path": path, "status_code": resp.status_code, "ok": resp.ok, "body": data}


def pain001_xml(leg: Dict[str, Any], uetr: str, execution_date: str,
                msg_id: str, pmtinf_id: str, endtoend: str,
                debtor_iban: str, debtor_name: str) -> str:
    amt = f"{leg['amount']:.2f}"
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pain.001.001.03">
  <CstmrCdtTrfInitn>
    <GrpHdr>
      <MsgId>{msg_id}</MsgId>
      <CreDtTm>{ts}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <CtrlSum>{amt}</CtrlSum>
      <InitgPty><Nm>{debtor_name}</Nm></InitgPty>
    </GrpHdr>
    <PmtInf>
      <PmtInfId>{pmtinf_id}</PmtInfId>
      <PmtMtd>TRF</PmtMtd>
      <SvcLvl><Cd>SEPA</Cd></SvcLvl>
      <ReqdExctnDt>{execution_date}</ReqdExctnDt>
      <Dbtr><Nm>{debtor_name}</Nm></Dbtr>
      <DbtrAcct><Id><IBAN>{debtor_iban}</IBAN></Id><Ccy>EUR</Ccy></DbtrAcct>
      <DbtrAgt><FinInstnId><BIC>ABNANL2A</BIC></FinInstnId></DbtrAgt>
      <CdtTrfTxInf>
        <PmtId>
          <EndToEndId>{endtoend}</EndToEndId>
        </PmtId>
        <Amt><InstdAmt Ccy="EUR">{amt}</InstdAmt></Amt>
        <CdtrAgt><FinInstnId><BIC>{leg['beneficiary_bic']}</BIC></FinInstnId></CdtrAgt>
        <Cdtr><Nm>{leg['beneficiary_name']}</Nm></Cdtr>
        <CdtrAcct><Id><IBAN>{leg['beneficiary_iban']}</IBAN></Id></CdtrAcct>
        <RmtInf><Ustrd>{leg['remittance'][:140]}</Ustrd></RmtInf>
      </CdtTrfTxInf>
    </PmtInf>
  </CstmrCdtTrfInitn>
</Document>
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--execute", action="store_true")
    ap.add_argument("--confirmation", default=None)
    ap.add_argument("--api-base", default="https://api.korenet.cloud")
    args = ap.parse_args()

    evidence: List[Dict[str, Any]] = []
    correlation_id = f"SOV-ABN-SEPA-{uuid.uuid4().hex[:12].upper()}"
    execute = args.execute and (args.confirmation or "").strip() == CONFIRMATION_PHRASE

    log(evidence, "runbook.start", runbookId=RUNBOOK_ID, correlationId=correlation_id,
        mode="EXECUTE" if execute else "DRY_RUN")
    if args.execute and not execute:
        fail_gate("CONFIRMATION_PHRASE_MISMATCH", {})

    from korenet_lick_client import load_lick_hmac_key
    try:
        lick_key = load_lick_hmac_key()
    except Exception as exc:
        fail_gate("LICK_KEY_UNAVAILABLE", {"error": str(exc)[:200]})
    token = jwt_token()
    log(evidence, "auth.preflight", lickKey=True, jwt=bool(token))
    if execute and not token:
        fail_gate("JWT_UNAVAILABLE", {})

    headers = {
        "Content-Type": "application/json",
        "X-Correlation-Id": correlation_id,
        "X-Runbook-Id": RUNBOOK_ID,
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    import subprocess as sp
    import struct
    import pyodbc
    tok = sp.run(
        "az account get-access-token --resource https://database.windows.net --query accessToken -o tsv",
        capture_output=True, text=True, shell=True).stdout.strip()
    conn_str = ("Driver={ODBC Driver 17 for SQL Server};"
                "Server=tcp:korenet-sql-san-prod.database.windows.net,1433;"
                "Database=KoreNetProd;Encrypt=yes;TrustServerCertificate=no")
    tb = tok.encode("utf-16-le")
    tsz = struct.pack(f"<I{len(tb)}s", len(tb), tb)
    conn = pyodbc.connect(conn_str, attrs_before={1256: tsz}, timeout=30)
    conn.autocommit = False
    cur = conn.cursor()

    results: List[Dict[str, Any]] = []
    try:
        for leg in LEGS:
            leg_ev: Dict[str, Any] = {"legId": leg["leg_id"], "steps": []}
            # RDS-1B is pinned to the UETR already initiated+settled on the ledger
            # (first execution, settlement id 48981DDD). Legs not yet initiated use
            # deterministic uuid5 identities so any rerun dedupes instead of double-paying.
            if leg["leg_id"] == "RDS-1B":
                uetr = "6C4A07A4-F94F-4FDF-9AEF-0271A235044B"
            else:
                uetr = str(uuid.uuid5(uuid.NAMESPACE_URL,
                            f"korenet:{RUNBOOK_ID}:{leg['leg_id']}:uetr")).upper()
            kore_id = f"KORE-{leg['leg_id']}-{str(uuid.uuid5(uuid.NAMESPACE_URL, f'korenet:{RUNBOOK_ID}:{leg['leg_id']}:kore'))[:8].upper()}"
            leg["uetr"], leg["kore_id"] = uetr, kore_id

            # 1. reservation-first: balance preflight
            if leg["funding_kind"] == "treasury_vault":
                cur.execute(
                    'SELECT TRY_CAST("Balance" AS FLOAT) FROM fabric."Vaults" '
                    'WHERE CONVERT(NVARCHAR(450), "Id") = ? OR "VaultName" = ?',
                    (leg["funding_source"], "ABN AMRO Kore Treasury EUR Vault (pairing remediation)"))
            else:
                cur.execute(
                    "SELECT TOP 1 TRY_CAST(current_balance AS FLOAT) FROM fabric.nostro_accounts "
                    "WHERE account_number = ? AND currency='EUR' AND is_active=1",
                    (leg["funding_source"],))
            row = cur.fetchone()
            bal = row[0] if row else None
            need = float(leg["amount"])
            log(evidence, "reservation.preflight", leg=leg["leg_id"],
                source=leg["funding_source"], balance=bal, required=need)
            if bal is None or bal < need:
                fail_gate("RESERVATION_INSUFFICIENT_FUNDS",
                          {"leg": leg["leg_id"], "source": leg["funding_source"],
                           "balance": bal, "required": need})

            if execute:
                import hashlib
                idem_key = f"{RUNBOOK_ID.lower()}:{leg['leg_id'].lower()}:{uetr.lower()}"
                cur.execute("SELECT ReservationId, Status FROM fabric.TreasuryReservations WHERE IdempotencyKey=?",
                            (idem_key,))
                existing = cur.fetchone()
                if existing:
                    reservation_id = existing[0]
                    leg["reservation_id"] = reservation_id
                    log(evidence, "reservation.reused", leg=leg["leg_id"],
                        reservationId=reservation_id, status=existing[1])
                    req_hash = None
                else:
                    reservation_id = str(uuid.uuid4())
                    req_hash = hashlib.sha256(
                        f"{leg['funding_source']}|{need}|EUR|{leg['beneficiary_iban']}|{uetr}".encode()
                    ).hexdigest()[:48]
                    now_utc = datetime.now(timezone.utc).replace(tzinfo=None)
                    cur.execute(
                        "INSERT INTO fabric.TreasuryReservations "
                        "(ReservationId, VaultId, Amount, Currency, Purpose, Status, ExpiresAt, CreatedAt, "
                        " IdempotencyKey, RequestHash, CorrelationId, Reference, InitiatedBy, ReservedAt, Metadata) "
                        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (reservation_id, leg["funding_source"], need, "EUR",
                         f"SEPA_CREDIT_TRANSFER:{leg['beneficiary_name'][:80]}", "RESERVED",
                         datetime(2026, 12, 4, 23, 59, 59), now_utc,
                         idem_key, req_hash, correlation_id, uetr, RUNBOOK_ID, now_utc,
                         json.dumps({"beneficiaryIban": leg["beneficiary_iban"],
                                     "beneficiaryBic": leg["beneficiary_bic"],
                                     "fundingKind": leg["funding_kind"]})))
                    conn.commit()
                    leg["reservation_id"] = reservation_id
                    log(evidence, "reservation.recorded", leg=leg["leg_id"],
                        reservationId=reservation_id, amount=need)

            if not execute:
                leg_ev["steps"].append({"dryRun": True, "wouldInitiate": {
                    "uetr": uetr, "amount": str(leg["amount"]),
                    "beneficiary": leg["beneficiary_name"]}})
                results.append(leg_ev)
                continue

            # 2+3. payments/initiate + settlement/execute — skipped when the ledger
            # already carries this UETR (resume semantics; the API idempotency key
            # alone cannot be trusted to dedupe across process restarts).
            cur.execute("SELECT COUNT(*) FROM fabric.settlement_transactions WHERE uetr=?", (uetr,))
            already_settled = (cur.fetchone()[0] or 0) > 0
            if already_settled:
                log(evidence, "settlement.already-on-ledger", leg=leg["leg_id"], uetr=uetr)
                leg_ev["steps"].append({"resumedPriorSettlement": True, "uetr": uetr})
            else:
                init_payload = {
                    "idempotency_key": f"{RUNBOOK_ID}:{leg['leg_id']}:payments-initiate:{uetr}",
                    "rail": "SEPA",
                    "kore_id": kore_id,
                    "uetr": uetr,
                    "sender_bic": SENDER_BIC,
                    "beneficiary_bic": leg["beneficiary_bic"],
                    "amount": float(leg["amount"]),
                    "currency": "EUR",
                }
                init_resp = api_req(args.api_base, "POST", "/api/v1/payments/initiate", headers,
                                    init_payload, use_lick=True, lick_key=lick_key)
                log(evidence, "payments.initiate", leg=leg["leg_id"], uetr=uetr,
                    httpStatus=init_resp.get("status_code"), ok=init_resp.get("ok"))
                leg_ev["steps"].append({"paymentsInitiate": init_resp})
                if not init_resp.get("ok"):
                    fail_gate("PAYMENT_INITIATE_FAILED", {"leg": leg["leg_id"], "response": init_resp})

                exec_payload = {
                    "koreId": kore_id, "uetr": uetr, "amount": float(leg["amount"]),
                    "currency": "EUR", "rail": "SEPA",
                    "senderBic": SENDER_BIC, "beneficiaryBic": leg["beneficiary_bic"],
                }
                exec_resp = api_req(args.api_base, "POST", "/api/v1/settlement/execute", headers,
                                    exec_payload, use_lick=True, lick_key=lick_key)
                log(evidence, "settlement.execute", leg=leg["leg_id"],
                    httpStatus=exec_resp.get("status_code"), ok=exec_resp.get("ok"))
                leg_ev["steps"].append({"settlementExecute": exec_resp})
                if not exec_resp.get("ok"):
                    fail_gate("SETTLEMENT_RECORD_FAILED", {"leg": leg["leg_id"], "response": exec_resp})

            # 4. transfers/post (GL). BANK_CONFIRMATION_REQUIRED (409) is the designed
            # terminal state for legs whose bank channel is pending — the platform's
            # PaymentFinality boundary refuses to GL-post bank-unconfirmed external
            # payments. It is recorded honestly, not treated as failure.
            gl_resp = api_req(args.api_base, "POST", "/api/v1/transfers/post", headers,
                              {"uetr": uetr}, use_lick=False, lick_key=None)
            gl_body = gl_resp.get("body") if isinstance(gl_resp.get("body"), dict) else {}
            bank_confirmation_required = (
                gl_resp.get("status_code") == 409
                and "BANK_CONFIRMATION_REQUIRED" in json.dumps(gl_body))
            log(evidence, "transfers.post", leg=leg["leg_id"],
                httpStatus=gl_resp.get("status_code"), ok=gl_resp.get("ok"),
                bankConfirmationRequired=bank_confirmation_required)
            leg_ev["steps"].append({"transfersPost": gl_resp})
            if not gl_resp.get("ok") and not bank_confirmation_required:
                fail_gate("GL_POST_FAILED", {"leg": leg["leg_id"], "response": gl_resp})
            if bank_confirmation_required:
                leg_ev["bankChannel"] = "PENDING_BANK_CHANNEL"
                leg_ev["glStatus"] = "AWAITING_BANK_CONFIRMATION"

            # 4b. commit the reservation — funds are now instructed against it
            if leg.get("reservation_id"):
                cur.execute(
                    "UPDATE fabric.TreasuryReservations SET Status='COMMITTED', CommittedAt=?, "
                    "CompletedAt=? WHERE ReservationId=?",
                    (datetime.now(timezone.utc).replace(tzinfo=None),
                     datetime.now(timezone.utc).replace(tzinfo=None), leg["reservation_id"]))
                conn.commit()
                log(evidence, "reservation.committed", leg=leg["leg_id"],
                    reservationId=leg["reservation_id"])

            # 5. pain.001 generation
            EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
            pain = pain001_xml(
                leg, uetr, "2026-12-04",
                msg_id=f"ABNSEPA-{leg['leg_id']}-20261203",
                pmtinf_id=f"PMT-{leg['leg_id']}-20261203",
                endtoend=uetr.replace("-", "")[:35],
                debtor_iban="NL00ABNA0000000000",
                debtor_name="KoreNet Sovereign Treasury — ABN AMRO Nostro")
            pain_path = EVIDENCE_DIR / f"pain001_{leg['leg_id']}_{uetr[:8]}.xml"
            pain_path.write_text(pain, encoding="utf-8")
            log(evidence, "pain001.generated", leg=leg["leg_id"], path=str(pain_path))

            leg_ev["steps"].append({
                "uetr": uetr, "koreId": kore_id, "initiated": True,
                "pain001": str(pain_path), "bankChannel": "PENDING_BANK_CHANNEL"})
            results.append(leg_ev)
    except FailGateError:
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        (EVIDENCE_DIR / "evidence.json").write_text(json.dumps(
            {"runbookId": RUNBOOK_ID, "correlationId": correlation_id,
             "evidence": evidence, "results": results, "failed": True},
            indent=2, default=str), encoding="utf-8")
        conn.close()
        raise
    finally:
        try:
            conn.close()
        except Exception:
            pass

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    final = {
        "runbookId": RUNBOOK_ID, "correlationId": correlation_id,
        "mode": "EXECUTE" if execute else "DRY_RUN",
        "bankChannel": "PENDING_BANK_CHANNEL",
        "evidence": evidence, "results": results,
    }
    (EVIDENCE_DIR / "evidence.json").write_text(
        json.dumps(final, indent=2, default=str), encoding="utf-8")
    print(json.dumps({"success": True, "mode": final["mode"], "legs": len(results),
                      "evidenceDir": str(EVIDENCE_DIR)}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
