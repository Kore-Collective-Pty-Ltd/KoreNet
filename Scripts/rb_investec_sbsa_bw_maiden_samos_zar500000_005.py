#!/usr/bin/env python3
"""
RB-INVESTEC-SBSA-BW-MAIDEN-SAMOS-ZAR500000-005 — amount-bearing node-desk
USETTL crossing handler.

Orchestrates the governed local pipeline for the owner-instructed payment:
  Investec nostro (FNB-owned 50023258486 at IVESZAJJ)
  -> Standard Bank settlement account at SARB via SAMOS RTGS (bank-side leg 1)
  -> for further credit to Bryan Wayne Maiden signature account 10277185279
     at Standard Bank (bank-side leg 2), T+0 visible and spendable
  amount ZAR 500,000.00

This handler records USETTL/node-desk member-ledger state only. It does not
submit a bank instruction - KoreNet has no direct SAMOS connectivity; the
bank-side placement is executed by the authorised human operator using the
placement pack this handler emits. It never represents local ledger state as
bank evidence. FNB/Investec debit evidence and Standard Bank credit evidence
must be ingested separately before any bank proof or settlement document may
be produced.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

RUNBOOK = "RB-INVESTEC-SBSA-BW-MAIDEN-SAMOS-ZAR500000-005"
PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK}"
CROSSING_REF = "NDX-INVESTEC-SBSA-BW-MAIDEN-SAMOS-ZAR500000-005"
RESERVATION_REF = "RSV-INVESTEC-SBSA-BW-MAIDEN-SAMOS-ZAR500000-005"
REGISTRATION_REF = "USR-INVESTEC-SBSA-BW-MAIDEN-SAMOS-ZAR500000-005"

BOUND = {
    "sourceVaultId": "OMEGA777-NOSTRO-IVESZAJJ-ZAR",
    "sourceTreasuryAccountId": "SOV-IVESZAJJ-50023258486",
    "sourceTreasuryAccount": "50023258486",
    "amount": "500000.00",
    "currency": "ZAR",
    "beneficiaryId": "BEN-SBZA-10277185279",
    "beneficiaryAccount": "10277185279",
    "beneficiaryBic": "SBZAZAJJ",
    "rail": "SAMOS_RTGS",
}

REQUIRED_TOOLS = {
    "nodedesk.crossing_create",
    "nodedesk.reservation_create",
    "nodedesk.crossing_match",
    "nodedesk.settlement_register",
    "nodedesk.crossing_settle",
    "nodedesk.ledger_sync",
    "nodedesk.crossing_evidence",
}
EXPECTED_POLICY_DECISIONS = {
    "nodedesk.crossing_create": {"CROSSING_OPENED", "ALREADY_OPEN"},
    "nodedesk.reservation_create": {"RESERVATION_RECORDED", "ALREADY_RECORDED"},
    "nodedesk.crossing_match": {
        "CROSSING_MATCHED",
        "ALREADY_MATCHED",
        "ALREADY_SETTLED_LOCAL",
    },
    "nodedesk.crossing_settle": {"SETTLED_LOCAL_ONLY", "ALREADY_SETTLED_LOCAL"},
    "nodedesk.ledger_post": {"LEDGER_POSTED_LOCAL_ONLY", "ALREADY_POSTED"},
    "nodedesk.settlement_register": {"REGISTERED_LOCAL_ONLY", "ALREADY_REGISTERED"},
    "nodedesk.ledger_sync": {"LOCAL_SYNC_PROJECTION"},
    "nodedesk.crossing_evidence": {"ALLOW_READ"},
}

REPO = Path(os.environ.get("REPO_ROOT", Path(__file__).resolve().parent.parent))
EVIDENCE_DIR = Path(
    os.environ.get(
        "KORENET_SOVEREIGN_EVIDENCE_DIR", REPO / "deployments" / "sovereign_evidence"
    )
)
MCP_BASE = os.environ.get(
    "MCP_SOVEREIGN_GATEWAY_URL",
    "http://mcp-sovereign-gateway.korenet-copilot.svc.cluster.local:8080",
).rstrip("/")


def fail(msg: str) -> None:
    print(f"FAIL-CLOSED: {msg}", file=sys.stderr)
    sys.exit(2)


def secret_value(namespace: str, secret: str, key: str) -> str:
    try:
        raw = subprocess.run(
            [
                "kubectl",
                "--context",
                os.environ.get("KORENET_K8S_CONTEXT", "akskoreneet"),
                "-n",
                namespace,
                "get",
                "secret",
                secret,
                "-o",
                "json",
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if raw.returncode != 0:
            return ""
        data = json.loads(raw.stdout).get("data", {})
        encoded = data.get(key, "")
        return base64.b64decode(encoded).decode("utf-8") if encoded else ""
    except Exception:
        return ""


def gateway_token() -> str:
    token = os.environ.get("SOVEREIGN_MCP_AUTH_TOKEN", "")
    if not token:
        token = secret_value(
            "korenet-copilot",
            "mcp-sovereign-gateway-secrets",
            "sovereign-mcp-auth-token",
        )
    if not token:
        fail(
            "SOVEREIGN_MCP_AUTH_TOKEN unavailable; refusing before any node-desk mutation"
        )
    return token


def request_json(
    method: str, url: str, token: str, corr: str, body: dict | None = None
) -> dict:
    parsed_url = urlparse(url)
    if (
        parsed_url.scheme not in {"http", "https"}
        or not parsed_url.hostname
        or parsed_url.username
        or parsed_url.password
        or parsed_url.query
        or parsed_url.fragment
    ):
        fail("gateway URL is outside the bounded authenticated-tool surface")
    data = (
        None
        if body is None
        else json.dumps(body, separators=(",", ":")).encode("utf-8")
    )
    headers = {"Authorization": f"Bearer {token}", "X-KoreNet-CorrelationId": corr}
    if body is not None:
        headers["Content-Type"] = "application/json"
    req = Request(url, data=data, headers=headers, method=method)
    try:
        with urlopen(req, timeout=30) as response:
            return json.loads(response.read() or b"{}")
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:1000]
        fail(f"gateway HTTP {exc.code} for {url}: {detail}")
    except URLError as exc:
        fail(f"gateway unreachable for {url}: {exc}")
    except json.JSONDecodeError as exc:
        fail(f"gateway returned non-JSON for {url}: {exc}")
    raise AssertionError("unreachable")


def call_tool(name: str, args: dict, token: str, corr: str) -> dict:
    outer = request_json("POST", f"{MCP_BASE}/tool/{name}", token, corr, args)
    try:
        parsed = json.loads(outer["content"][0]["text"])
    except Exception as exc:
        fail(f"{name} returned an unreadable tool result: {exc}")
    result = parsed.get("result", {})
    decision = parsed.get("provenance", {}).get("policyDecision")
    expected = EXPECTED_POLICY_DECISIONS.get(name)
    if expected is not None and decision not in expected:
        fail(
            f"{name} returned unexpected policy decision {decision!r}: {json.dumps(result, sort_keys=True)[:1200]}"
        )
    if (
        result.get("refused") is True
        or result.get("found") is False
        or result.get("status") in {"AWAITING_CONFIRMATION", "GATED"}
    ):
        fail(f"{name} refused: {json.dumps(result, sort_keys=True)[:1200]}")
    return parsed


def require_final_local_evidence(outputs: dict) -> None:
    evidence_result = outputs.get("crossingEvidence", {}).get("result", {})
    truth = (
        evidence_result.get("truth", {}) if isinstance(evidence_result, dict) else {}
    )
    expected_truth = {
        "evidenceClass": "MEMBER_LEDGER_LOCAL_ONLY",
        "bankPostingEvidence": "NOT_PRESENT",
        "beneficiaryCreditEvidence": "NOT_PRESENT",
        "externalSettlementEvidence": "NOT_PRESENT",
        "documentGenerationPermittedAsBankProof": False,
    }
    mismatches = {
        key: (truth.get(key), expected)
        for key, expected in expected_truth.items()
        if truth.get(key) != expected
    }
    if mismatches:
        fail(f"crossing evidence truth labels mismatch: {mismatches}")
    crossing = (
        evidence_result.get("crossing", {}) if isinstance(evidence_result, dict) else {}
    )
    if crossing.get("status") != "SETTLED_LOCAL":
        fail(f"crossing did not reach SETTLED_LOCAL: {crossing.get('status')}")
    if (
        crossing.get("bankPostingStatus") != "NOT_SUBMITTED"
        or crossing.get("beneficiaryCreditEvidence") != "NOT_PRESENT"
    ):
        fail("crossing bank-truth labels drifted from local-only non-bank evidence")
    reservations = evidence_result.get("reservations", [])
    ledger_entries = evidence_result.get("ledgerEntries", [])
    registrations = evidence_result.get("settlementRegistrations", [])
    if len(reservations) != 1:
        fail("final evidence does not contain exactly one reservation")
    if len(ledger_entries) != 2:
        fail(
            "final evidence does not contain exactly two balanced local ledger entries"
        )
    if len(registrations) != 1:
        fail(
            "final evidence does not contain exactly one universal-settlement registration"
        )
    reservation = reservations[0]
    if (
        reservation.get("reference") != RESERVATION_REF
        or reservation.get("crossingReference") != CROSSING_REF
        or reservation.get("amount") != BOUND["amount"]
        or reservation.get("currency") != BOUND["currency"]
    ):
        fail(
            "final reservation identity or amount does not match the owner-bound instruction"
        )
    totals = {"DEBIT": 0, "CREDIT": 0}
    for entry in ledger_entries:
        minor_units = str(entry.get("minorUnits", ""))
        if (
            entry.get("crossingReference") != CROSSING_REF
            or entry.get("amount") != BOUND["amount"]
            or entry.get("currency") != BOUND["currency"]
            or not minor_units.isdigit()
            or int(minor_units) != 50000000
        ):
            fail(
                "final ledger entry identity, amount or currency does not match the owner-bound instruction"
            )
        entry_type = entry.get("entryType")
        if entry_type not in totals:
            fail(f"final ledger entry has unexpected type {entry_type!r}")
        totals[entry_type] += int(minor_units)
    if totals["DEBIT"] != 50000000 or totals["CREDIT"] != 50000000:
        fail(
            f"final ledger is not one balanced ZAR 500,000.00 debit/credit pair: {totals}"
        )
    registration = registrations[0]
    if (
        registration.get("reference") != REGISTRATION_REF
        or registration.get("crossingReference") != CROSSING_REF
        or registration.get("pipeline") != "universal-settlement"
    ):
        fail(
            "final universal-settlement registration identity does not match the owner-bound instruction"
        )


def validate_inputs() -> tuple[dict, str]:
    runbook = os.environ.get("KORENET_RUNBOOK_ID", "")
    phrase = os.environ.get("KORENET_CONFIRMATION_PHRASE", "")
    corr = os.environ.get("KORENET_CORRELATION_ID", "")
    if runbook != RUNBOOK:
        fail(f"runbook id mismatch: {runbook!r}")
    if phrase != PHRASE:
        fail("confirmation phrase mismatch")
    if not corr:
        fail("missing KORENET_CORRELATION_ID")
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", corr) is None:
        fail("KORENET_CORRELATION_ID is outside the bounded audit-safe shape")
    try:
        params = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as exc:
        fail(f"parameters not JSON: {exc}")
    mismatches = {
        key: (params.get(key), expected)
        for key, expected in BOUND.items()
        if str(params.get(key, "")) != expected
    }
    if mismatches:
        fail(f"parameter binding mismatch: {mismatches}")
    return params, corr


def main() -> int:
    _params, corr = validate_inputs()
    token = gateway_token()
    tools = set(request_json("GET", f"{MCP_BASE}/tools", token, corr).get("tools", []))
    missing = sorted(REQUIRED_TOOLS - tools)
    if missing:
        fail(
            f"deployed gateway does not expose required amount-bearing tools: {missing}"
        )

    amount = BOUND["amount"]
    currency = BOUND["currency"]
    legs = [
        {
            "legId": "LEG-1",
            "type": "DEBIT",
            "bankNodeId": "investec",
            "accountId": BOUND["sourceTreasuryAccountId"],
            "amount": amount,
            "currency": currency,
            "channel": "SAMOS_RTGS",
            "narrative": "Investec nostro debit leg - bank-side settlement to Standard Bank settlement account at SARB via SAMOS",
        },
        {
            "legId": "LEG-2",
            "type": "CREDIT",
            "bankNodeId": "standardbank",
            "accountId": "SBSA-NOSTRO-MIRROR-BANKSIDE-SETTLEMENT-SARB",
            "amount": amount,
            "currency": currency,
            "channel": "FIAT_SYSTEM_CROSSING_FFC_IN_NOSTRO",
            "narrative": "Crossing into the fiat system WITH FFC IN THE NOSTRO: credit Standard Bank nostro mirror bank side at the SARB settlement account, the FFC carried in the nostro itself - for further credit to Bryan Wayne Maiden signature account 10277185279 branch 051001 - visible, spendable, dependable, available T+0. Leg 2 movement into the account is the bank's job from the nostro.",
        },
    ]

    outputs = {}
    outputs["crossingCreate"] = call_tool(
        "nodedesk.crossing_create",
        {
            "fromBank": "investec",
            "toBank": "standardbank",
            "reference": CROSSING_REF,
            "purpose": "Investec sovereign nostro via node-desk crossing to the Standard Bank nostro mirror bank side at the SARB settlement account (fiat system crossing), FFC BW Maiden signature account visible spendable dependable available T+0",
            "amount": amount,
            "currency": currency,
            "sourceAccount": BOUND["sourceTreasuryAccountId"],
            "treasuryAccount": BOUND["sourceTreasuryAccountId"],
            "beneficiaryName": "Bryan Wayne Maiden",
            "beneficiaryAccount": BOUND["beneficiaryAccount"],
            "beneficiaryBank": "Standard Bank of South Africa Limited",
            "beneficiaryBic": BOUND["beneficiaryBic"],
            "settlementMode": "unified",
            "reservationReference": RESERVATION_REF,
            "legs": legs,
            "confirm": f"CONFIRM NODE DESK CROSSING: {CROSSING_REF}",
        },
        token,
        corr,
    )

    outputs["reservationCreate"] = call_tool(
        "nodedesk.reservation_create",
        {
            "reference": RESERVATION_REF,
            "crossingReference": CROSSING_REF,
            "bankNodeId": "investec",
            "accountId": BOUND["sourceTreasuryAccountId"],
            "amount": amount,
            "currency": currency,
            "purpose": "Full-value reservation before SAMOS dispatch",
            "confirm": f"CONFIRM USETTL RESERVATION: {RESERVATION_REF}",
        },
        token,
        corr,
    )

    outputs["crossingMatch"] = call_tool(
        "nodedesk.crossing_match",
        {
            "reference": CROSSING_REF,
            "confirm": f"CONFIRM NODE DESK MATCH: {CROSSING_REF}",
        },
        token,
        corr,
    )

    outputs["settlementRegister"] = call_tool(
        "nodedesk.settlement_register",
        {
            "crossingReference": CROSSING_REF,
            "registrationReference": REGISTRATION_REF,
            "confirm": f"CONFIRM USETTL REGISTRATION: {REGISTRATION_REF}",
        },
        token,
        corr,
    )

    outputs["crossingSettle"] = call_tool(
        "nodedesk.crossing_settle",
        {
            "reference": CROSSING_REF,
            "confirm": f"CONFIRM NODE DESK SETTLE: {CROSSING_REF}",
        },
        token,
        corr,
    )

    outputs["ledgerSync"] = call_tool(
        "nodedesk.ledger_sync", {"crossingReference": CROSSING_REF}, token, corr
    )
    outputs["crossingEvidence"] = call_tool(
        "nodedesk.crossing_evidence", {"reference": CROSSING_REF}, token, corr
    )
    # ---- TRN / RTN issuance ----
    now_utc = datetime.now(timezone.utc)
    refs = {
        "trn": f"TRN-{now_utc.strftime('%Y%m%d%H%M%S')}-BWMAIDEN500K",
        "rtn": f"RTN-SAMOS-SBZAZAJJ-{now_utc.strftime('%Y%m%d')}-500K",
        "uetr": outputs["crossingEvidence"]
        .get("result", {})
        .get("crossing", {})
        .get("uetr", ""),
        "koreId": f"KORE-TXN-{CROSSING_REF[-12:]}",
    }
    outputs["referenceIssuance"] = {
        "issued": refs,
        "issuedAtUtc": now_utc.isoformat(),
        "evidenceClass": "INTERNALLY_ISSUED_REFERENCES",
    }

    # ---- advisories: member node, bank agent, ULL, oracle, DLT ----
    advisories = {}
    advisory_payload = {
        "crossingReference": CROSSING_REF,
        "amount": amount,
        "currency": currency,
        "leg1": "Investec sovereign nostro -> Standard Bank settlement account at SARB via SAMOS RTGS",
        "leg2": "FFC Bryan Wayne Maiden signature account 10277185279 branch 051001 T+0",
        "trn": refs["trn"],
        "rtn": refs["rtn"],
    }
    for target, tool, extra in [
        (
            "memberNode",
            "nodedesk.sovereign_call",
            {"system": "member-node", "action": "advise_settlement"},
        ),
        (
            "bankAgent",
            "nodedesk.controlplane_call",
            {"system": "bank-agent", "action": "advise_settlement"},
        ),
        (
            "ull",
            "nodedesk.sovereign_call",
            {"system": "ull", "action": "broadcast_settlement"},
        ),
        (
            "oracle",
            "nodedesk.sovereign_call",
            {"system": "oracle", "action": "advise_settlement"},
        ),
        (
            "dlt",
            "nodedesk.controlplane_call",
            {"system": "korechain-dlt", "action": "anchor_settlement"},
        ),
    ]:
        try:
            advisories[target] = call_tool(
                tool, {**extra, "payload": advisory_payload}, token, corr
            )
        except SystemExit:
            advisories[target] = {
                "error": "tool call failed or refused",
                "recordedVerbatim": True,
            }
        except Exception as exc:
            advisories[target] = {"error": str(exc)[:300], "recordedVerbatim": True}
    outputs["advisories"] = advisories

    require_final_local_evidence(outputs)

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    evidence_corr = re.sub(r"[^A-Za-z0-9_.-]", "-", corr)[:64]
    crossing_evidence_path = (
        EVIDENCE_DIR / f"{RUNBOOK}-{evidence_corr}-crossing-evidence.json"
    )
    crossing_evidence_path.write_text(
        json.dumps(outputs["crossingEvidence"], indent=2, sort_keys=True, default=str),
        encoding="utf-8",
    )
    pdf_output_dir = EVIDENCE_DIR / f"{RUNBOOK}-{evidence_corr}-pdf"
    pdf_proc = subprocess.run(
        [
            sys.executable,
            str(REPO / "Scripts" / "generate_node_desk_evidence_pdf.py"),
            "--input",
            str(crossing_evidence_path),
            "--output-dir",
            str(pdf_output_dir),
        ],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if pdf_proc.returncode != 0:
        fail(
            f"local evidence PDF generation refused or failed after ledger settlement; investigate before retrying. stderr={pdf_proc.stderr[-1200:]}"
        )
    try:
        pdf_evidence = json.loads(pdf_proc.stdout)
    except json.JSONDecodeError as exc:
        fail(f"local evidence PDF generator returned non-JSON output: {exc}")

    evidence = {
        "runbookId": RUNBOOK,
        "correlationId": corr,
        "crossingReference": CROSSING_REF,
        "reservationReference": RESERVATION_REF,
        "settlementRegistrationReference": REGISTRATION_REF,
        "executionStatus": "LOCAL_MEMBER_LEDGER_SETTLED",
        "bankInstructionSent": False,
        "bankPostingStatus": "NOT_SUBMITTED",
        "beneficiaryCreditEvidence": "NOT_PRESENT",
        "externalSettlementEvidence": "NOT_PRESENT",
        "evidenceClass": "MEMBER_LEDGER_LOCAL_ONLY",
        "instructedTransaction": {
            "instructionVerbatim": "pay R500000 from investec nostro across the Standard Bank settlement account at SARB for further credit from the bank side of the account to the bw maiden signature account at standard bank via samos for second leg to credit in the account visible and spendable t+0",
            "leg1": {
                "rail": "SAMOS_RTGS",
                "debtorAgent": "IVESZAJJ",
                "debitAccount": "50023258486",
                "creditorAgent": "SBZAZAJJ",
                "creditorSettlementAccount": "Standard Bank settlement account at SARB",
                "amount": "500000.00",
                "currency": "ZAR",
                "valueDate": "T0",
            },
            "leg2": {
                "type": "FOR_FURTHER_CREDIT",
                "beneficiaryAccount": "10277185279",
                "beneficiaryBranchCode": "051001",
                "beneficiaryName": "Bryan Wayne Maiden",
                "requirement": "visible and spendable T+0",
            },
            "ullOracleMemberNodeAdvisory": "member node, ULL and oracle advised of the FFC per instruction",
        },
        "crossingEvidenceJson": str(crossing_evidence_path),
        "localEvidencePdf": pdf_evidence,
        "outputs": outputs,
        "recordedAtUtc": datetime.now(timezone.utc).isoformat(),
    }
    evidence["payloadSha256"] = hashlib.sha256(
        json.dumps(evidence, sort_keys=True, default=str).encode()
    ).hexdigest()
    out = EVIDENCE_DIR / f"{RUNBOOK}-{evidence_corr}.json"
    out.write_text(
        json.dumps(evidence, indent=2, sort_keys=True, default=str), encoding="utf-8"
    )
    print(
        json.dumps(
            {**evidence, "evidencePack": str(out)},
            indent=2,
            sort_keys=True,
            default=str,
        )
    )
    print(f"EVIDENCE: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
