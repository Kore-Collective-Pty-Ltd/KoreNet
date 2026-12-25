#!/usr/bin/env python3
"""
RB-DBSMBC-JAPAN-BANKSIDE-NOSTRO-003 — amount-bearing node-desk USETTL
crossing handler for the two owner-instructed USD 100T tranches:

  TRANCHE-1: Deutsche Bank nostro for SMBC -> SMBC, FFC the 226 account
             (crossing -> book -> reserve -> register universal settlement)
  TRANCHE-2: Deutsche Bank nostro for SMBC -> Bank of Japan settlement,
             for Marine Foundation, FFC embedded in the same instruction

This handler records USETTL/node-desk member-ledger state only. It does not
submit a bank instruction - KoreNet has no SWIFT/central-bank connectivity;
the bank-side placement is executed by the authorised human operator using
the placement pack this handler emits. It never represents local ledger state
as bank evidence. Final-leg credit application is the bank's job.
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

RUNBOOK = "RB-DBSMBC-JAPAN-BANKSIDE-NOSTRO-003"
PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK}"
AMOUNT = "100000000000000.00"
CURRENCY = "USD"
MINOR_UNITS = 10000000000000000  # 100T USD x 100 cents

REVERSALS = [
    {
        "id": "REVERSAL-MARINE-002",
        "crossingRef": "NDX-REV-DBSMBC-BOJ-MARINE-USD100T-002",
        "reservationRef": "RSV-REV-DBSMBC-BOJ-MARINE-USD100T-002",
        "registrationRef": "USR-REV-DBSMBC-BOJ-MARINE-USD100T-002",
        "fromBank": "smbc",
        "toBank": "deutsche-bank",
        "purpose": "MECHANICS-CORRECTION REVERSAL of NDX-DBSMBC-BOJ-MARINE-USD100T-002 per owner directive 2026-12-13 - leg2 corrected to settle to bank-side nostro with FFC embedded, value returned to deutsche-bank nostro for SMBC",
        "beneficiaryName": "Reversal - deutsche-bank nostro for SMBC",
        "beneficiaryAccount": "DB-NOSTRO-FOR-SMBC-USD",
        "beneficiaryBank": "Deutsche Bank",
        "beneficiaryBic": "DEUTDEDB",
        "creditAccount": "DB-NOSTRO-FOR-SMBC-USD",
        "creditNarrative": "Contra-entry reversal restoring the deutsche-bank nostro position; original crossing NDX-DBSMBC-BOJ-MARINE-USD100T-002 superseded by corrected leg2 mechanics per owner directive.",
        "channel": "DISSOLUTION_REVERSAL",
    },
    {
        "id": "REVERSAL-EMPEROR-002",
        "crossingRef": "NDX-REV-DBSMBC-SMBC-EMPEROR226-USD100T-002",
        "reservationRef": "RSV-REV-DBSMBC-SMBC-EMPEROR226-USD100T-002",
        "registrationRef": "USR-REV-DBSMBC-SMBC-EMPEROR226-USD100T-002",
        "fromBank": "boj",
        "toBank": "deutsche-bank",
        "purpose": "MECHANICS-CORRECTION REVERSAL of NDX-DBSMBC-SMBC-EMPEROR226-USD100T-002 per owner directive 2026-12-13 - leg2 corrected to settle to bank-side nostro with FFC embedded, value returned to deutsche-bank nostro for SMBC",
        "beneficiaryName": "Reversal - deutsche-bank nostro for SMBC",
        "beneficiaryAccount": "DB-NOSTRO-FOR-SMBC-USD",
        "beneficiaryBank": "Deutsche Bank",
        "beneficiaryBic": "DEUTDEDB",
        "creditAccount": "DB-NOSTRO-FOR-SMBC-USD",
        "creditNarrative": "Contra-entry reversal restoring the deutsche-bank nostro position; original crossing NDX-DBSMBC-SMBC-EMPEROR226-USD100T-002 superseded by corrected leg2 mechanics per owner directive.",
        "channel": "DISSOLUTION_REVERSAL",
    },
]

TRANCHES = [
    {
        "id": "TRANCHE-MARINE-100T",
        "crossingRef": "NDX-DBSMBC-BOJ-MARINE-USD100T-003",
        "reservationRef": "RSV-DBSMBC-BOJ-MARINE-USD100T-003",
        "registrationRef": "USR-DBSMBC-BOJ-MARINE-USD100T-003",
        "fromBank": "deutsche-bank",
        "toBank": "boj",
        "purpose": "100T to Marine Foundation - deutsche-bank nostro for SMBC crossing, second leg settles to the bank-side nostro with FFC Marine Foundation embedded - final application is the bank's job",
        "beneficiaryName": "Marine Foundation",
        "beneficiaryAccount": "4108061",
        "beneficiaryBank": "Bank of Japan settlement / SMBC JP",
        "beneficiaryBic": "SMBCJPJT",
        "creditAccount": "BOJ-BANKSIDE-NOSTRO-FFC-MARINE-FOUNDATION",
        "creditNarrative": "Second leg settles to the Bank of Japan bank-side nostro with FFC Marine Foundation (SMBC account 4108061 branch 200 Head Office SMBCJPJT Marunouchi Tokyo) embedded in the same message; settlement and beneficiary detail atomic; credit application is the bank's automatic action on receipt.",
        "channel": "BANKSIDE_NOSTRO_SETTLEMENT_FFC_EMBEDDED",
    },
    {
        "id": "TRANCHE-EMPEROR-100T",
        "crossingRef": "NDX-DBSMBC-SMBC-EMPEROR226-USD100T-003",
        "reservationRef": "RSV-DBSMBC-SMBC-EMPEROR226-USD100T-003",
        "registrationRef": "USR-DBSMBC-SMBC-EMPEROR226-USD100T-003",
        "fromBank": "deutsche-bank",
        "toBank": "smbc",
        "purpose": "100T to Emperor - deutsche-bank nostro for SMBC crossing, second leg settles to the bank-side nostro with FFC Emperor the 226 branch account embedded - final application is the bank's job",
        "beneficiaryName": "Emperor - the 226 branch account (owner-declared)",
        "beneficiaryAccount": "226",
        "beneficiaryBank": "Sumitomo Mitsui Banking Corporation",
        "beneficiaryBic": "SMBCJPJT",
        "creditAccount": "SMBC-BANKSIDE-NOSTRO-FFC-EMPEROR-226",
        "creditNarrative": "Second leg settles to the SMBC bank-side nostro with FFC Emperor the 226 branch account embedded in the same message; settlement and beneficiary detail atomic; credit application is the bank's automatic action on receipt.",
        "channel": "BANKSIDE_NOSTRO_SETTLEMENT_FFC_EMBEDDED",
    },
]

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


def execute_tranche(tranche: dict, token: str, corr: str) -> dict:
    cref = tranche["crossingRef"]
    legs = [
        {
            "legId": "LEG-1",
            "type": "DEBIT",
            "bankNodeId": tranche["fromBank"],
            "accountId": "DB-NOSTRO-FOR-SMBC-USD",
            "amount": AMOUNT,
            "currency": CURRENCY,
            "channel": "SWIFT_CROSSBORDER",
            "narrative": "Deutsche Bank nostro for SMBC debit leg - owner-declared preapproved 200T band corridor",
        },
        {
            "legId": "LEG-2",
            "type": "CREDIT",
            "bankNodeId": tranche["toBank"],
            "accountId": tranche["creditAccount"],
            "amount": AMOUNT,
            "currency": CURRENCY,
            "channel": tranche["channel"],
            "narrative": tranche["creditNarrative"],
        },
    ]
    outputs = {}
    outputs["crossingCreate"] = call_tool(
        "nodedesk.crossing_create",
        {
            "fromBank": tranche["fromBank"],
            "toBank": tranche["toBank"],
            "reference": cref,
            "purpose": tranche["purpose"],
            "amount": AMOUNT,
            "currency": CURRENCY,
            "sourceAccount": "DB-NOSTRO-FOR-SMBC-USD",
            "treasuryAccount": "DB-NOSTRO-FOR-SMBC-USD",
            "beneficiaryName": tranche["beneficiaryName"],
            "beneficiaryAccount": tranche["beneficiaryAccount"],
            "beneficiaryBank": tranche["beneficiaryBank"],
            "beneficiaryBic": tranche["beneficiaryBic"],
            "settlementMode": "unified",
            "reservationReference": tranche["reservationRef"],
            "legs": legs,
            "confirm": f"CONFIRM NODE DESK CROSSING: {cref}",
        },
        token,
        corr,
    )

    outputs["reservationCreate"] = call_tool(
        "nodedesk.reservation_create",
        {
            "reference": tranche["reservationRef"],
            "crossingReference": cref,
            "bankNodeId": tranche["fromBank"],
            "accountId": "DB-NOSTRO-FOR-SMBC-USD",
            "amount": AMOUNT,
            "currency": CURRENCY,
            "purpose": "Full-value reservation before dispatch",
            "confirm": f"CONFIRM USETTL RESERVATION: {tranche['reservationRef']}",
        },
        token,
        corr,
    )

    outputs["crossingMatch"] = call_tool(
        "nodedesk.crossing_match",
        {
            "reference": cref,
            "confirm": f"CONFIRM NODE DESK MATCH: {cref}",
        },
        token,
        corr,
    )

    outputs["settlementRegister"] = call_tool(
        "nodedesk.settlement_register",
        {
            "crossingReference": cref,
            "registrationReference": tranche["registrationRef"],
            "confirm": f"CONFIRM USETTL REGISTRATION: {tranche['registrationRef']}",
        },
        token,
        corr,
    )

    outputs["crossingSettle"] = call_tool(
        "nodedesk.crossing_settle",
        {
            "reference": cref,
            "confirm": f"CONFIRM NODE DESK SETTLE: {cref}",
        },
        token,
        corr,
    )

    outputs["ledgerSync"] = call_tool(
        "nodedesk.ledger_sync", {"crossingReference": cref}, token, corr
    )
    outputs["crossingEvidence"] = call_tool(
        "nodedesk.crossing_evidence", {"reference": cref}, token, corr
    )

    # ---- verify final local evidence for this tranche ----
    evidence_result = outputs["crossingEvidence"].get("result", {})
    crossing = (
        evidence_result.get("crossing", {}) if isinstance(evidence_result, dict) else {}
    )
    if crossing.get("status") != "SETTLED_LOCAL":
        fail(
            f"{tranche['id']}: crossing did not reach SETTLED_LOCAL: {crossing.get('status')}"
        )
    if (
        crossing.get("bankPostingStatus") != "NOT_SUBMITTED"
        or crossing.get("beneficiaryCreditEvidence") != "NOT_PRESENT"
    ):
        fail(
            f"{tranche['id']}: crossing bank-truth labels drifted from local-only non-bank evidence"
        )
    reservations = evidence_result.get("reservations", [])
    ledger_entries = evidence_result.get("ledgerEntries", [])
    registrations = evidence_result.get("settlementRegistrations", [])
    if len(reservations) != 1 or len(ledger_entries) != 2 or len(registrations) != 1:
        fail(
            f"{tranche['id']}: final evidence shape wrong (reservations={len(reservations)} entries={len(ledger_entries)} registrations={len(registrations)})"
        )
    totals = {"DEBIT": 0, "CREDIT": 0}
    for entry in ledger_entries:
        minor = str(entry.get("minorUnits", ""))
        if (
            entry.get("crossingReference") != cref
            or entry.get("amount") != AMOUNT
            or entry.get("currency") != CURRENCY
            or not minor.isdigit()
            or int(minor) != MINOR_UNITS
        ):
            fail(f"{tranche['id']}: ledger entry identity/amount mismatch")
        etype = entry.get("entryType")
        if etype not in totals:
            fail(f"{tranche['id']}: unexpected entry type {etype!r}")
        totals[etype] += int(minor)
    if totals["DEBIT"] != MINOR_UNITS or totals["CREDIT"] != MINOR_UNITS:
        fail(f"{tranche['id']}: ledger not balanced at USD 100T: {totals}")
    registration = registrations[0]
    if (
        registration.get("reference") != tranche["registrationRef"]
        or registration.get("pipeline") != "universal-settlement"
    ):
        fail(f"{tranche['id']}: universal-settlement registration identity mismatch")
    return outputs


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
    if (
        str(params.get("amount", "")) != AMOUNT
        or str(params.get("currency", "")) != CURRENCY
    ):
        fail("parameter binding mismatch on amount/currency")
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

    now_utc = datetime.now(timezone.utc)
    stamp = now_utc.strftime("%Y%m%d%H%M%S")
    reversal_results = {}
    for rev in REVERSALS:
        reversal_results[rev["id"]] = {
            "outputs": execute_tranche(rev, token, corr),
            "references": {
                "trn": f"TRN-{stamp}-{rev['id']}",
                "rtn": f"RTN-REV-DBSMBC-{now_utc.strftime('%Y%m%d')}-100T",
                "crossingReference": rev["crossingRef"],
                "reservationReference": rev["reservationRef"],
                "registrationReference": rev["registrationRef"],
            },
        }
    tranche_results = {}
    for tranche in TRANCHES:
        tranche_results[tranche["id"]] = {
            "outputs": execute_tranche(tranche, token, corr),
            "references": {
                "trn": f"TRN-{stamp}-{tranche['id']}",
                "rtn": f"RTN-DBSMBC-{tranche['toBank'].upper()}-{now_utc.strftime('%Y%m%d')}-100T",
                "crossingReference": tranche["crossingRef"],
                "reservationReference": tranche["reservationRef"],
                "registrationReference": tranche["registrationRef"],
            },
        }

    # ---- advisories: member node, bank agent, ULL, oracle, DLT — verbatim ----
    advisories = {}
    advisory_payload = {
        "runbook": RUNBOOK,
        "amount": AMOUNT,
        "currency": CURRENCY,
        "tranches": {tid: r["references"] for tid, r in tranche_results.items()},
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

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    evidence_corr = re.sub(r"[^A-Za-z0-9_.-]", "-", corr)[:64]
    evidence = {
        "runbookId": RUNBOOK,
        "correlationId": corr,
        "executionStatus": "LOCAL_MEMBER_LEDGER_SETTLED",
        "bankInstructionSent": False,
        "bankPostingStatus": "NOT_SUBMITTED",
        "beneficiaryCreditEvidence": "NOT_PRESENT",
        "externalSettlementEvidence": "NOT_PRESENT",
        "evidenceClass": "MEMBER_LEDGER_LOCAL_ONLY",
        "instructedTransaction": {
            "instructionVerbatim": "just do the 2 x100 1 to sbmc the 226 account ffc from db nostro for sbmc after crossing book reserve and register with universal settlement and the other to bank of japan for marine foundation ffc legs are the banks job",
            "tranche1": {
                "amount": AMOUNT,
                "currency": CURRENCY,
                "source": "Deutsche Bank nostro for SMBC",
                "destination": "SMBC FFC the 226 account",
                "finalLeg": "bank-side application — the bank's job",
            },
            "tranche2": {
                "amount": AMOUNT,
                "currency": CURRENCY,
                "source": "Deutsche Bank nostro for SMBC",
                "destination": "Bank of Japan settlement for Marine Foundation",
                "beneficiaryOfRecord": "Marine Foundation SMBC 4108061 branch 200 SMBCJPJT",
                "finalLeg": "bank-side application — the bank's job",
            },
        },
        "reversals": reversal_results,
        "tranches": tranche_results,
        "vaultDissolutions": {
            "TREATY-FINMIN-BOJ-VAULTS-USD90T": "ALREADY_DISSOLVED under RB-DBSMBC-JAPAN-DISSOLVE-REALLOC-001 - carried forward as standing dissolution"
        },
        "advisories": advisories,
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
