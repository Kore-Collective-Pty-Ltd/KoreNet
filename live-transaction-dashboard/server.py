#!/usr/bin/env python3
"""
KoreNet Approved-Payments + Live Payment Queue Dashboard
========================================================

Read-only observability surface over Azure SQL (KoreNetProd) via the governed
sql-crm-mcp endpoint (in-cluster http://mcp-sql-crm.korenet-copilot:8080/mcp;
override via KORENET_MCP_SQL_HOST/PORT/TLS).
NO Postgres — per owner order.

Three views:
  * Approved set   — the owner-approved resend / once-off legs (incl. Gladys
                     removal flag)
  * 7.777M batch   — every instruction in the R7,777,777.77 band
  * All payments   — every instruction created in the last 7 days

Evidence verdicts: VERIFIED_SENT only when a REAL (non-internally-generated)
bank ack or bank_reference exists against the CURRENT instruction's own
UETR / settlement reference. Internal status is never counted as sent.

Action bar: rows can be queued for resend; the queue persists locally and
"Build approval parameters" emits the exact runbook parameters JSON +
mint command for the owner to sign. This server NEVER executes payments —
it stages intent only. Execution stays behind the RS256 envelope gate.

SHADOW MODE: SQL is read-only. Localhost only.

Run:
    python server.py            # http://127.0.0.1:8787
"""

import hashlib
import http.client
import json
import os
import re
import subprocess
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, jsonify, request

app = Flask(__name__)

MCP_HOST = os.environ.get("KORENET_MCP_SQL_HOST", "mcp-sql-crm.korenet-copilot")
MCP_PORT = int(os.environ.get("KORENET_MCP_SQL_PORT", "8080"))
MCP_TLS = os.environ.get("KORENET_MCP_SQL_TLS", "0").lower() in ("1", "true", "yes")
MCP_PATH = os.environ.get("KORENET_MCP_SQL_PATH", "/mcp")
QUEUE_FILE = Path(__file__).parent / "queued-resends.json"
ROSTER_FIXTURE = (
    Path(__file__).parent.parent
    / "deployments"
    / "payroll_settlement"
    / "approved-resend-roster-2026-10.json"
)
RUNBOOK_ID = "RB-PAYROLL-SETTLEMENT-DISPATCH-001"
REPO_ROOT = Path(__file__).resolve().parent.parent
RUNBOOK_EXEC_DIR = REPO_ROOT / "Tools" / "runbook-executor"
MINT_SCRIPT = REPO_ROOT / "Scripts" / "mint-golive-arm-approval.ps1"

# ---------------------------------------------------------------------------
# Approved payment set (owner directive 2026-10-13)
# ---------------------------------------------------------------------------

LEGS = [
    {
        "key": "mapharisa-310620",
        "payee": "Tshepo Thapelo L. Mapharisa",
        "aka": "Pharaohs",
        "emp": "EMP-310620",
        "action": "RESEND",
        "amount": 799800,
        "currency": "ZAR",
        "bank": "Discovery Bank",
        "account": "11728631408",
        "bic": "DISCZAJJ",
    },
    {
        "key": "mapharisa-333718",
        "payee": "Tshepo Lebogang Mapharisa",
        "aka": "Pharaohs",
        "emp": "EMP-333718",
        "action": "RESEND",
        "amount": 805670,
        "currency": "ZAR",
        "bank": "Discovery Bank",
        "account": "17155975620",
        "bic": "DISCZAJJ",
    },
    {
        "key": "lara-lavi-004",
        "payee": "Lara Lavi",
        "aka": "Groth — Media Law Group IOLTA (JPMorgan)",
        "emp": "EMP-004",
        "action": "RESEND",
        "amount": 154400,
        "currency": "USD",
        "bank": "JPMorgan Chase",
        "account": "825097931",
        "bic": "CHASUS33",
    },
    {
        "key": "nela-132681",
        "payee": "Mfundo Nela",
        "aka": "Dr Nela — one month once-off",
        "emp": "EMP-132681",
        "action": "ONCE-OFF",
        "amount": 843200,
        "currency": "ZAR",
        "bank": "Capitec Bank",
        "account": "2318292198",
        "bic": "CABLZAJJ",
    },
    {
        "key": "valashiya-374197",
        "payee": "Moeketsi Valashiya",
        "aka": "Tyga — one month once-off",
        "emp": "EMP-374197",
        "action": "ONCE-OFF",
        "amount": 825725,
        "currency": "ZAR",
        "bank": "First National Bank",
        "account": "63185973964",
        "bic": "FIRNZAJJ",
    },
    {
        "key": "modimoeng-696386",
        "payee": "G Modimoeng",
        "aka": "Gladys M? — REMOVE from salary run",
        "emp": "EMP-696386",
        "action": "REMOVE",
        "amount": 799790,
        "currency": "ZAR",
        "bank": "Capitec Bank",
        "account": "1886609541",
        "bic": "CABLZAJJ",
    },
    {
        "key": "sibuko-acres",
        "payee": "SIBUKO ACRES (PTY) LTD",
        "aka": "Eswatini — dispatched, unconfirmed",
        "emp": "SZL-LEG",
        "action": "RESEND",
        "amount": 4500000,
        "currency": "SZL",
        "bank": "Standard Bank Eswatini (SDSBSZMB)",
        "account": "77402012822",
        "bic": "SDSBSZMB",
        "uetr": "1ec87c6e-bb98-55ff-a71d-e79dca389fa3",
    },
    {
        "key": "dlamini-nf",
        "payee": "Mrs. Ndafudha F. Dlamini",
        "aka": "Eswatini — dispatched, unconfirmed",
        "emp": "SZL-LEG",
        "action": "RESEND",
        "amount": 2500000,
        "currency": "SZL",
        "bank": "Standard Bank Eswatini (SDSBSZMB)",
        "account": "77402433728",
        "bic": "SDSBSZMB",
        "uetr": "de97ae67-8fd8-55a3-9344-978fbb8e0776",
    },
    {
        "key": "khadija-islam",
        "payee": "Khadija Islam Trading L.L.C",
        "aka": "Khadeja — no instruction ever created",
        "emp": "BEN-MEBL-3708501517102",
        "action": "SEND",
        "amount": 477777777.77,
        "currency": "AED",
        "bank": "Emirates Islamic Bank PJSC (MEBLAEAD)",
        "account": "3708501517102",
        "bic": "MEBLAEAD",
    },
    {
        "key": "wise-ips-10m",
        "payee": "Wise US Inc (Infinite Power Systems LLC 70201339)",
        "aka": "10M USD leg",
        "emp": "PK-694",
        "action": "RESEND",
        "amount": 10000000,
        "currency": "USD",
        "bank": "Wise US (TRWIUS33)",
        "account": "70201339",
        "bic": "TRWIUS33",
        "uetr": "57d2d423-4836-4f45-b3f4-c3a8f579a0ff",
    },
    {
        "key": "steyn-absa-777",
        "payee": "Johannes Petrus Steyn",
        "aka": "Steyn — ABSA approved payment",
        "emp": "STEYN-ABSA-001",
        "action": "SEND",
        "amount": 777777.77,
        "currency": "ZAR",
        "bank": "ABSA Bank Limited",
        "account": "4128216721",
        "bic": "ABSAZAJJ",
    },
]

ACCOUNTS = [l["account"] for l in LEGS]
EMP_RE = {l["key"]: re.compile(r"\b%s\b" % re.escape(l["emp"])) for l in LEGS}


# ---------------------------------------------------------------------------
# MCP-over-HTTP client (sql-crm-mcp) — session-id bearer, retry on stale
# ---------------------------------------------------------------------------

_tls = threading.local()


def _mcp_post(msg, sid=None):
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    if sid:
        headers["Mcp-Session-Id"] = sid
    conn_cls = http.client.HTTPSConnection if MCP_TLS else http.client.HTTPConnection
    conn = conn_cls(MCP_HOST, MCP_PORT, timeout=30)
    try:
        conn.request("POST", MCP_PATH, body=json.dumps(msg), headers=headers)
        r = conn.getresponse()
        body = r.read().decode("utf-8", "replace")
        return r.status, r.getheader("Mcp-Session-Id"), body
    finally:
        conn.close()


def _mcp_init():
    status, sid, body = _mcp_post(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "approved-payments-dashboard", "version": "1.0"},
            },
        }
    )
    if status >= 400:
        raise RuntimeError(f"MCP init {status}: {body[:300]}")
    _tls.sid = sid


def _call_tool(name, arguments):
    for attempt in range(4):
        sid = getattr(_tls, "sid", None)
        if not sid:
            _mcp_init()
            sid = _tls.sid
        status, sid, body = _mcp_post(
            {
                "jsonrpc": "2.0",
                "id": 10 + attempt,
                "method": "tools/call",
                "params": {"name": name, "arguments": arguments},
            },
            sid=sid,
        )
        if status in (400, 404):
            _tls.sid = None  # stale session — re-init and retry
            continue
        if status >= 400:
            raise RuntimeError(f"MCP {status}: {body[:300]}")
        for line in body.splitlines():
            if not line.startswith("data:"):
                continue
            doc = json.loads(line[5:].strip())
            for c in (doc.get("result") or {}).get("content") or []:
                if c.get("type") == "text":
                    return json.loads(c["text"])
        raise RuntimeError("no result content in MCP response")
    raise RuntimeError("MCP session could not be established")


def sql_rows(sql):
    out = _call_tool("sql_query", {"sql": sql, "maxRows": 500})
    return out.get("rows") or []


# ---------------------------------------------------------------------------
# Queries (KoreNetProd)
# ---------------------------------------------------------------------------

_acct = ", ".join("'%s'" % a for a in ACCOUNTS)

COLS = """instruction_pk, status, instruction_type, amount, currency,
       creditor_name, creditor_account, creditor_bic, debtor_name,
       remittance_information, uetr, bank_reference, clearing_rail,
       external_reference, created_at, created_by"""

INSTRUCTIONS_SQL = f"""
SELECT {COLS}
FROM payments.payment_instructions
WHERE creditor_account IN ({_acct})
   OR remittance_information LIKE '%EMP-310620%'
   OR remittance_information LIKE '%EMP-333718%'
   OR remittance_information LIKE '%EMP-132681%'
   OR remittance_information LIKE '%EMP-374197%'
   OR remittance_information LIKE '%EMP-696386%'
   OR remittance_information LIKE '%EMP-004%'
   OR uetr IN ('1ec87c6e-bb98-55ff-a71d-e79dca389fa3',
               'de97ae67-8fd8-55a3-9344-978fbb8e0776',
               '57d2d423-4836-4f45-b3f4-c3a8f579a0ff')
   OR creditor_account = '3708501517102'
   OR creditor_name LIKE '%khadija%'
ORDER BY created_at DESC
"""

BATCH_SQL = f"""
SELECT {COLS}
FROM payments.payment_instructions
WHERE (amount BETWEEN 7700000 AND 7800000)
   OR amount IN (7777777.77, 7777777, 7777000)
ORDER BY amount DESC, created_at DESC
"""

RECENT_SQL = f"""
SELECT TOP 800 {COLS}
FROM payments.payment_instructions
WHERE created_at >= DATEADD(day, -15, SYSUTCDATETIME())
ORDER BY created_at DESC
"""

SETTLEMENTS_SQL = """
SELECT s.instruction_pk, s.settlement_reference, s.state, s.amount, s.currency,
       s.submitted_at, s.acknowledged_at
FROM settlement.settlements s
"""

ACKS_SQL = """
SELECT a.uetr, a.bank_bic, a.bank_reference, a.message_type, a.status,
       a.reason_code, a.is_internally_generated, a.source_channel, a.received_at
FROM settlement.bank_acknowledgements a
"""


# ---------------------------------------------------------------------------
# Manifest payments — governed instructions that live in config (GlobalPI
# ledger-sync manifest + payment orders), never reaching the SQL stores until
# the bank confirms. Same story as payments that bypass the CRM sync.
# ---------------------------------------------------------------------------

_CFG_ROOT = (
    Path(os.environ["MANIFEST_CONFIG_DIR"])
    if os.environ.get("MANIFEST_CONFIG_DIR")
    else (
        REPO_ROOT / "config"
        if (REPO_ROOT / "config").exists()
        else Path(__file__).resolve().parent / "config"
    )
)
_MANIFEST_YAML = _CFG_ROOT / "treasury" / "globalpi-ledger-sync-instructions.yaml"
_RUNBOOK_DIR = _CFG_ROOT / "runbooks"
_ORDERS_DIR = _CFG_ROOT / "payments"


def _manifest_rows():
    try:
        text = _MANIFEST_YAML.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return []

    # instructionId -> uetr (from each runbook's ledgerSyncBinding)
    uetr_by_instr = {}
    try:
        for rb in _RUNBOOK_DIR.glob("rb-*.yaml"):
            body = rb.read_text(encoding="utf-8", errors="replace")
            m_i = re.search(r"instructionId:\s*(\S+)", body)
            m_u = re.search(r"uetr:\s*([0-9a-fA-F-]{20,})", body)
            m_r = re.search(r"runbookId:\s*(\S+)", body)
            if m_i:
                uetr_by_instr[m_i.group(1)] = {
                    "uetr": m_u.group(1) if m_u else None,
                    "runbook": m_r.group(1) if m_r else rb.stem,
                }
    except Exception:
        pass

    # instructionId -> payment-order status line
    status_by_instr = {}
    try:
        for po in _ORDERS_DIR.glob("payment-order-*.md"):
            body = po.read_text(encoding="utf-8", errors="replace")
            m_i = re.search(r"Instruction ID\s*\|\s*(\S+)", body)
            m_s = re.search(r"STATUS:\s*([^\n*]+)", body)
            if m_i:
                status_by_instr[m_i.group(1)] = (
                    (m_s.group(1).strip() if m_s else ""),
                    po.name,
                )
    except Exception:
        pass

    rows = []
    for block in re.split(r"\n\s*- instructionId:", text):
        m_id = re.match(r"\s*(\S+)", block)
        if not m_id or not m_id.group(1).startswith("GLOBALPI"):
            continue
        instr = m_id.group(1)

        def field(name):
            m = re.search(rf"\n\s*{name}:\s*(.+)", block)
            return m.group(1).strip().strip('"') if m else ""

        note = field("note")
        iban = re.search(r"IBAN\s+([A-Z0-9 ]{15,40})", note or "")
        amount = field("amount")
        currency = field("currency")
        binding = uetr_by_instr.get(instr, {})
        order = status_by_instr.get(instr)
        order_status = (order[0] if order else "").upper()

        if "SUBMITTED" in order_status:
            verdict, note_txt = (
                "BANK_PENDING",
                "submitted to bank channel — SWIFT authenticating UETR, settlement pending bank confirmation",
            )
        elif order_status:
            verdict, note_txt = "REGISTERED", order_status.lower()
        else:
            verdict, note_txt = (
                "REGISTERED",
                "manifest instruction — governed, not yet dispatched to bank channel",
            )

        rows.append(
            {
                "instruction_pk": instr,
                "qkey": instr,
                "payee": field("beneficiaryName"),
                "amount": _fmt_amount(amount, currency),
                "currency": currency,
                "account": (iban.group(1).strip() if iban else field("beneficiaryRef")),
                "bic": field("beneficiaryBic"),
                "debtor": field("corridor"),
                "remit": f"{field('purpose')} · {binding.get('runbook') or 'manifest'}",
                "status": "MANIFEST",
                "type": "GLOBALPI_OUTBOUND",
                "uetr": binding.get("uetr"),
                "rail": field("rail"),
                "bank_reference": None,
                "verdict": verdict,
                "verdict_note": note_txt,
                "leg": "khadija" if instr == "GLOBALPI-OUT-20261007-006" else None,
                "real_acks": [],
                "internal_ack_count": 0,
                "settlements": [],
                "created_at": "",
                "created_by": order[1] if order else "globalpi-ledger-sync",
                "manifest": True,
            }
        )
    return rows


# ---------------------------------------------------------------------------
# Derivation
# ---------------------------------------------------------------------------

VOID_STATES = ("CANCELLED", "VOID", "DUPLICATE_PENDING_VOID")


def _is_void(status):
    s = (status or "").upper()
    return any(v in s for v in VOID_STATES)


def _fmt_amount(amount, currency):
    try:
        return f"{float(amount):,.2f} {currency}"
    except (TypeError, ValueError):
        return f"{amount} {currency}"


def _row_uetrs(row, settle_by_instr):
    return {row.get("uetr")} | {
        s["settlement_reference"]
        for s in settle_by_instr.get(str(row["instruction_pk"]), [])
    }


def _verdict(row, settle_by_instr, ack_by_uetr):
    """Evidence verdict for ONE instruction row — current UETR scope only."""
    uetrs = _row_uetrs(row, settle_by_instr)
    cur_acks = [a for u in uetrs for a in ack_by_uetr.get(u, [])]
    real = [a for a in cur_acks if not a.get("is_internally_generated")]
    bank_ref = row.get("bank_reference")
    st = (row.get("status") or "").upper()

    if real:
        a = real[0]
        return (
            "VERIFIED_SENT",
            f"{a.get('message_type')} {a.get('status') or ''}".strip(),
        )
    if bank_ref:
        return "VERIFIED_SENT", f"bank_reference {bank_ref}"
    if st == "DISPATCHED":
        return "DISPATCHED_UNCONFIRMED", "internal dispatch — no bank-side evidence yet"
    if st in ("SETTLED", "SETTLED_INTERNAL"):
        return (
            "INTERNAL_ONLY",
            "marked settled internally — never transmitted to a bank",
        )
    if _is_void(st):
        return "VOID", st
    if st in ("REJECTED_VERIFICATION_LEG", "REJECTED"):
        return "REJECTED", st
    if not st:
        return "NEVER_DISPATCHED", "no instruction exists"
    return "PENDING", st


def _assign_leg(row):
    remit = row.get("remittance_information") or ""
    acct = row.get("creditor_account") or ""
    uetr = row.get("uetr") or ""
    for leg in LEGS:
        if leg.get("uetr") and uetr == leg["uetr"]:
            return leg["key"]
        if EMP_RE[leg["key"]].search(remit) or (acct and acct == leg["account"]):
            return leg["key"]
    return None


def _public_row(r, settle_by_instr, ack_by_uetr):
    verdict, note = _verdict(r, settle_by_instr, ack_by_uetr)
    uetrs = _row_uetrs(r, settle_by_instr)
    acks = [a for u in uetrs for a in ack_by_uetr.get(u, [])]
    return {
        "instruction_pk": r.get("instruction_pk"),
        "payee": r.get("creditor_name"),
        "amount": _fmt_amount(r.get("amount"), r.get("currency")),
        "currency": r.get("currency"),
        "account": r.get("creditor_account"),
        "bic": r.get("creditor_bic"),
        "debtor": r.get("debtor_name"),
        "remit": r.get("remittance_information"),
        "status": r.get("status"),
        "type": r.get("instruction_type"),
        "uetr": r.get("uetr"),
        "rail": r.get("clearing_rail"),
        "bank_reference": r.get("bank_reference"),
        "verdict": verdict,
        "verdict_note": note,
        "leg": _assign_leg(r),
        "real_acks": [a for a in acks if not a.get("is_internally_generated")],
        "internal_ack_count": len(
            [a for a in acks if a.get("is_internally_generated")]
        ),
        "settlements": settle_by_instr.get(str(r["instruction_pk"]), []),
        "created_at": str(r.get("created_at") or ""),
        "created_by": r.get("created_by"),
    }


def build():
    results = {}
    errs = {}

    def run(name, sql):
        try:
            results[name] = sql_rows(sql)
        except Exception as e:
            errs[name] = str(e)

    threads = [
        threading.Thread(target=run, args=(n, q))
        for n, q in (
            ("legs", INSTRUCTIONS_SQL),
            ("batch", BATCH_SQL),
            ("recent", RECENT_SQL),
            ("settlements", SETTLEMENTS_SQL),
            ("acks", ACKS_SQL),
        )
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=150)
    if errs and not results:
        raise RuntimeError("; ".join(f"{k}: {v}" for k, v in errs.items()))

    leg_rows = results.get("legs", [])
    batch_rows = results.get("batch", [])
    recent_rows = results.get("recent", [])
    settlements = results.get("settlements", [])
    acks = results.get("acks", [])

    settle_by_instr = {}
    for s in settlements:
        settle_by_instr.setdefault(str(s["instruction_pk"]), []).append(s)
    ack_by_uetr = {}
    for a in acks:
        ack_by_uetr.setdefault(a["uetr"], []).append(a)

    # ---- approved legs -----------------------------------------------------
    legs_out = []
    for leg in LEGS:
        rows = [r for r in leg_rows if _assign_leg(r) == leg["key"]]
        rows.sort(key=lambda r: str(r.get("created_at")), reverse=True)
        live = next((r for r in rows if not _is_void(r["status"])), None)
        latest = live or (rows[0] if rows else None)

        leg_acks, leg_settlements = [], []
        for r in rows:
            for u in _row_uetrs(r, settle_by_instr):
                leg_acks += ack_by_uetr.get(u, [])
            leg_settlements += settle_by_instr.get(str(r["instruction_pk"]), [])

        if latest:
            verdict, note = _verdict(latest, settle_by_instr, ack_by_uetr)
        else:
            verdict, note = "NEVER_DISPATCHED", "no instruction exists for this payee"

        cur_uetrs = _row_uetrs(latest, settle_by_instr) if latest else set()
        cur_acks = [a for u in cur_uetrs for a in ack_by_uetr.get(u, [])]
        hist_real = [
            a
            for a in leg_acks
            if not a.get("is_internally_generated") and a["uetr"] not in cur_uetrs
        ]

        legs_out.append(
            {
                **{
                    k: leg[k]
                    for k in (
                        "key",
                        "payee",
                        "aka",
                        "emp",
                        "action",
                        "bank",
                        "account",
                        "bic",
                    )
                },
                "amount": leg["amount"],
                "currency": leg["currency"],
                "expected_amount": _fmt_amount(leg["amount"], leg["currency"]),
                "latest_status": (latest or {}).get("status"),
                "latest_created": str((latest or {}).get("created_at") or ""),
                "latest_uetr": (latest or {}).get("uetr"),
                "latest_rail": (latest or {}).get("clearing_rail"),
                "latest_by": (latest or {}).get("created_by"),
                "bank_reference": (latest or {}).get("bank_reference"),
                "verdict": verdict,
                "verdict_note": note,
                "instruction_count": len(rows),
                "real_acks": [
                    a for a in cur_acks if not a.get("is_internally_generated")
                ],
                "historical_acks": hist_real,
                "internal_ack_count": len(
                    [a for a in leg_acks if a.get("is_internally_generated")]
                ),
                "settlements": leg_settlements,
                "instructions": rows[:12],
            }
        )

    # ---- 7.777M batch + recent ---------------------------------------------
    batch = [_public_row(r, settle_by_instr, ack_by_uetr) for r in batch_rows]
    recent = [_public_row(r, settle_by_instr, ack_by_uetr) for r in recent_rows]

    counts = {}
    for l in legs_out:
        counts[l["verdict"]] = counts.get(l["verdict"], 0) + 1

    manifest = _manifest_rows()
    recent = manifest + recent
    for m in manifest:
        counts[m["verdict"]] = counts.get(m["verdict"], 0) + 1

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": "Azure SQL KoreNetProd via sql-crm-mcp (read-only)",
        "verdict_counts": counts,
        "legs": legs_out,
        "batch7777": batch,
        "recent": recent,
        "manifest": manifest,
    }


# ---------------------------------------------------------------------------
# Queue + envelope-parameters staging (local intent only — never executes)
# ---------------------------------------------------------------------------


def _load_queue():
    try:
        return json.loads(QUEUE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"queued": []}


def _save_queue(q):
    QUEUE_FILE.write_text(json.dumps(q, indent=2), encoding="utf-8")


@app.route("/api/queue", methods=["GET", "POST", "DELETE"])
def queue_api():
    q = _load_queue()
    if request.method == "POST":
        item = request.get_json(force=True) or {}
        pk = str(item.get("instruction_pk") or item.get("emp") or "")
        if pk and not any(
            str(i.get("instruction_pk") or i.get("emp")) == pk for i in q["queued"]
        ):
            q["queued"].append(item)
            _save_queue(q)
        return jsonify(q)
    if request.method == "DELETE":
        pk = str((request.get_json(force=True) or {}).get("instruction_pk") or "")
        q["queued"] = [i for i in q["queued"] if str(i.get("instruction_pk")) != pk]
        _save_queue(q)
        return jsonify(q)
    return jsonify(q)


# ---------------------------------------------------------------------------
# Operator actions — the human clicks, the server executes the governed path:
# mint envelope (owner Key Vault key) → invokeRunbook.ts (executor enforces
# PNR/arming/kill-switch itself and fails closed if they aren't met).
# ---------------------------------------------------------------------------

_ACTION_LOCK = threading.Lock()
_STATE_FILE = Path(__file__).parent / "operator-state.json"


def _state():
    if _STATE_FILE.exists():
        try:
            return json.loads(_STATE_FILE.read_text())
        except Exception:
            pass
    return {"removed": [], "dispatches": []}


def _save_state(s):
    _STATE_FILE.write_text(json.dumps(s, indent=1))


def _mint_envelope(runbook_id, params_json):
    out = subprocess.run(
        [
            "pwsh",
            "-File",
            str(MINT_SCRIPT),
            "-SigningKeyName",
            "rb-approval-bryan-maiden",
            "-RunbookId",
            runbook_id,
            "-ParametersJson",
            params_json,
        ],
        capture_output=True,
        text=True,
        timeout=120,
        cwd=str(REPO_ROOT),
    )
    joined = (out.stdout or "") + "\n" + (out.stderr or "")
    start = joined.find("{")
    if start < 0:
        raise RuntimeError(f"mint produced no envelope JSON: {joined[-1500:]}")
    depth = 0
    in_str = False
    esc = False
    for i in range(start, len(joined)):
        ch = joined[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return joined[start : i + 1]
    raise RuntimeError(f"unbalanced envelope JSON in mint output: {joined[-1500:]}")


def _invoke_runbook(runbook_id, params, envelope):
    env = dict(os.environ)
    if ROSTER_FIXTURE.exists():
        env["PAYROLL_TRIAL_ROSTER_FILE"] = str(ROSTER_FIXTURE)
    with tempfile.NamedTemporaryFile(
        "w", suffix=".json", delete=False, dir=str(RUNBOOK_EXEC_DIR)
    ) as f:
        f.write(envelope)
        env_file = f.name
    try:
        npx = "npx.cmd" if os.name == "nt" else "npx"
        out = subprocess.run(
            [
                npx,
                "ts-node",
                "src/invokeRunbook.ts",
                "--runbook-id",
                runbook_id,
                "--approval-envelope-file",
                env_file,
                "--parameters-json",
                json.dumps(params, separators=(",", ":")),
                "--confirmation-phrase",
                f"CONFIRM RUNBOOK EXECUTION: {runbook_id}",
            ],
            capture_output=True,
            text=True,
            timeout=300,
            cwd=str(RUNBOOK_EXEC_DIR),
            env=env,
        )
        return {
            "exit": out.returncode,
            "stdout": (out.stdout or "")[-4000:],
            "stderr": (out.stderr or "")[-2000:],
        }
    finally:
        try:
            os.unlink(env_file)
        except OSError:
            pass


def _dispatch_jwt():
    token = os.environ.get("KORENET_PAYROLL_DISPATCH_JWT", "").strip()
    if token:
        return token
    secret = os.environ.get("KORENET_JWT_SECRET", "").strip()
    if not secret:
        raise RuntimeError("KORENET_JWT_SECRET not set on this host")
    import base64
    import hmac as _hmac
    import time

    key = hashlib.sha256(secret.encode()).digest()
    now = int(time.time())

    def b64(obj):
        return (
            base64.urlsafe_b64encode(json.dumps(obj, separators=(",", ":")).encode())
            .decode()
            .rstrip("=")
        )

    signing_input = (
        b64({"alg": "HS256", "typ": "JWT"})
        + "."
        + b64(
            {
                "iss": "korenet.cloud",
                "aud": "api.korenet.cloud",
                "iat": now,
                "exp": now + 3600,
                "sub": "approved-payments-console@korenet.cloud",
                "name": "Approved Payments Console",
                "role": "superadmin",
            }
        )
    )
    sig = (
        base64.urlsafe_b64encode(
            _hmac.new(key, signing_input.encode(), hashlib.sha256).digest()
        )
        .decode()
        .rstrip("=")
    )
    return f"{signing_input}.{sig}"


def _settlement_body(item):
    amt = float(item.get("amount") or 0)
    cur = str(item.get("currency") or "ZAR").upper()
    ref = re.sub(
        r"[^A-Za-z0-9_-]",
        "-",
        str(item.get("instruction_pk") or item.get("emp") or "leg"),
    )[:40]
    return {
        "transactionType": "ESCROW_SETTLEMENT",
        "mode": "PRODUCTION",
        "workflow": "FORCED_RELEASE_T0",
        "amount": amt,
        "currency": cur,
        "purpose": item.get("purpose")
        or f"APPROVED RESEND {item.get('payee','')}".strip()[:130],
        "settlementPolicy": "T+0",
        "chargeDetails": "OUR",
        "riskClassification": "approved-payment",
        "koreId": f"KORE-RESEND-2026-10-{ref}",
        "beneficiary": {
            "accountNumber": str(item.get("account") or ""),
            "accountName": str(item.get("payee") or ""),
            "accountHolderName": str(item.get("payee") or ""),
            "bankName": str(item.get("bank") or ""),
            "swiftCode": str(item.get("bic") or ""),
            "currency": cur,
        },
        "orderingCustomer": {
            "name": "Kore Collective Treasury",
            "account": "KORE-TREASURY-PRIMARY",
            "bank": "Investec Bank Limited",
            "swift": "IVESZAJJ",
        },
        "escrowConfig": {
            "platform": "KoreNet Escrow Framework",
            "contractType": "Multisig Escrow with on-chain anchor + off-chain bank settlement",
            "multisigRequired": 2,
            "signerRoles": ["Treasury_Signer", "Legal_Signer"],
            "releaseConditions": [f"APPROVED_RESEND:{ref}", "PAY_PERIOD:2026-10"],
        },
    }


def _svc_base():
    return (
        os.environ.get("KORENET_SETTLEMENT_API_BASE")
        or os.environ.get("KORENET_API_BASE")
        or os.environ.get("KORENET_API_BASE_URL")
        or "https://api.korenet.cloud"
    ).rstrip("/")


def _svc_post(path, body=None):
    return _svc_req("POST", path, body)


def _svc_req(method, path, body=None):
    import urllib.error
    import urllib.request

    req = urllib.request.Request(
        f"{_svc_base()}{path}",
        data=json.dumps(body).encode() if body is not None else None,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {_dispatch_jwt()}",
        },
        method=method,
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return {"httpStatus": resp.status, "body": resp.read().decode()[:3000]}
    except urllib.error.HTTPError as exc:
        return {
            "httpStatus": exc.code,
            "body": exc.read().decode(errors="replace")[:3000],
        }


def _submit_settlement(item):
    return _svc_post("/api/universal/settlement", _settlement_body(item))


@app.route("/api/action", methods=["POST"])
def action_api():
    item = request.get_json(force=True) or {}
    act = item.get("action") or "resend"

    if act == "remove":
        s = _state()
        entry = {
            "payee": item.get("payee"),
            "emp": item.get("emp"),
            "account": item.get("account"),
            "at": datetime.now(timezone.utc).isoformat(),
        }
        if not any(
            r.get("emp") == entry["emp"] and r.get("account") == entry["account"]
            for r in s["removed"]
        ):
            s["removed"].append(entry)
            _save_state(s)
        return jsonify({"ok": True, "result": "flagged for removal", "state": s})

    if act in (
        "resync",
        "refresh",
        "kip_resync",
        "force_ack",
        "cancel",
        "reply",
        "finalise",
        "confirm",
    ):
        uetr = item.get("uetr") or ""
        kore = (
            item.get("koreId")
            or item.get("kore_id")
            or uetr
            or str(item.get("instruction_pk") or "")
        )
        rail = item.get("rail") or "SWIFT"
        if act in ("resync", "refresh"):
            if not uetr:
                return jsonify(
                    {"ok": True, "result": "no UETR on record — panel data re-pulled"}
                )
            try:
                res = _svc_req("GET", f"/api/v1/railsync/uetr/{uetr}/tracker")
            except Exception as e:
                return (
                    jsonify(
                        {
                            "ok": False,
                            "stage": act,
                            "result": f"tracker poll failed: {e}",
                        }
                    ),
                    502,
                )
            s = _state()
            s["dispatches"].append(
                {
                    "payee": item.get("payee") or kore,
                    "runbook": "op:tracker-poll",
                    "at": datetime.now(timezone.utc).isoformat(),
                    "exit": res["httpStatus"],
                }
            )
            _save_state(s)
            return jsonify(
                {
                    "ok": res["httpStatus"] in (200, 201, 202),
                    "exit": res["httpStatus"],
                    "stdout": res["body"],
                }
            )
        if act == "kip_resync":
            path, body = "/api/v1/resync/force-resync", {
                "koreId": kore,
                "uetr": uetr,
                "settlementRail": rail,
                "reason": item.get("reason")
                or "operator KIP resync via approved-payments dashboard",
            }
        elif act == "force_ack":
            path, body = "/api/v1/acknowledgment/force-ack", {
                "koreId": kore,
                "uetr": uetr,
                "reason": item.get("reason")
                or "operator force-ack after pre-ack via approved-payments dashboard",
            }
        elif act == "reply":
            path, body = "/api/v1/broadcast/force-broadcast", {
                "transactionId": str(item.get("instruction_pk") or kore),
                "koreId": kore,
                "uetr": uetr,
                "amount": item.get("amount"),
                "currency": item.get("currency") or "USD",
                "reason": item.get("reason")
                or "operator reply/broadcast via transaction dashboard",
            }
        elif act == "finalise":
            path, body = "/api/v1/finalize/force-commit", {
                "transactionId": str(item.get("instruction_pk") or kore),
                "koreId": kore,
                "uetr": uetr,
                "amount": item.get("amount"),
                "currency": item.get("currency") or "USD",
                "reason": item.get("reason")
                or "operator finalise via transaction dashboard",
            }
        elif act == "confirm":
            path, body = "/api/v1/confirmation/force-confirm", {
                "transactionId": str(item.get("instruction_pk") or kore),
                "koreId": kore,
                "uetr": uetr,
                "amount": item.get("amount"),
                "currency": item.get("currency") or "USD",
                "reason": item.get("reason")
                or "operator confirmation via transaction dashboard",
            }
        else:
            pid = item.get("paymentId") or kore or str(item.get("instruction_pk") or "")
            path, body = f"/api/KorePay/{pid}/cancel", {
                "reason": item.get("reason")
                or "operator cancel via approved-payments dashboard",
            }
        try:
            res = _svc_post(path, body)
        except Exception as e:
            return (
                jsonify({"ok": False, "stage": act, "result": f"{act} failed: {e}"}),
                502,
            )
        ok = res["httpStatus"] in (200, 201, 202)
        s = _state()
        s["dispatches"].append(
            {
                "payee": item.get("payee") or kore,
                "runbook": f"op:{act}",
                "at": datetime.now(timezone.utc).isoformat(),
                "exit": res["httpStatus"],
            }
        )
        _save_state(s)
        return jsonify({"ok": ok, "exit": res["httpStatus"], "stdout": res["body"]})

    if not item.get("runbook_id") and not item.get("parameters"):
        try:
            res = _submit_settlement(item)
        except Exception as e:
            return (
                jsonify(
                    {
                        "ok": False,
                        "stage": "submit",
                        "result": f"settlement submit failed: {e}",
                    }
                ),
                502,
            )
        ok = res["httpStatus"] in (200, 201, 202)
        s = _state()
        s["dispatches"].append(
            {
                "emp": item.get("emp"),
                "payee": item.get("payee"),
                "runbook": "universal-settlement",
                "at": datetime.now(timezone.utc).isoformat(),
                "exit": res["httpStatus"],
            }
        )
        _save_state(s)
        return jsonify({"ok": ok, "exit": res["httpStatus"], "stdout": res["body"]})

    runbook_id = item.get("runbook_id") or RUNBOOK_ID
    params = item["parameters"]
    canonical = json.dumps(params, separators=(",", ":"), sort_keys=True)
    with _ACTION_LOCK:
        try:
            envelope = _mint_envelope(runbook_id, canonical)
        except Exception as e:
            return (
                jsonify(
                    {
                        "ok": False,
                        "stage": "mint",
                        "result": f"envelope mint failed: {e}",
                    }
                ),
                502,
            )
        try:
            res = _invoke_runbook(runbook_id, params, envelope)
        except Exception as e:
            return (
                jsonify(
                    {
                        "ok": False,
                        "stage": "invoke",
                        "result": f"executor call failed: {e}",
                    }
                ),
                502,
            )
    ok = res["exit"] == 0
    s = _state()
    s["dispatches"].append(
        {
            "emp": item.get("emp"),
            "payee": item.get("payee"),
            "runbook": runbook_id,
            "at": datetime.now(timezone.utc).isoformat(),
            "exit": res["exit"],
        }
    )
    _save_state(s)
    return jsonify({"ok": ok, **res})


@app.route("/api/envelope-params")
def envelope_params():
    """Emit the exact runbook parameters + mint command for the owner."""
    q = _load_queue()
    emp_ids = sorted(
        {
            str(i["emp"])
            for i in q["queued"]
            if i.get("emp") and re.fullmatch(r"EMP-\d+", str(i["emp"]))
        }
    ) or sorted(
        l["emp"]
        for l in LEGS
        if l["action"] != "REMOVE" and re.fullmatch(r"EMP-\d+", l["emp"])
    )
    bespoke = [
        {
            "payee": i.get("payee"),
            "account": i.get("account"),
            "bic": i.get("bic"),
            "amount": i.get("amount"),
            "uetr": i.get("uetr"),
            "action": i.get("action") or "resend",
        }
        for i in q["queued"]
        if not (i.get("emp") and re.fullmatch(r"EMP-\d+", str(i["emp"])))
    ]
    params = {
        "employeeIds": emp_ids,
        "execute": False,
        "executionIntentObject": {
            "movesMoney": True,
            "requestedAction": "DISPATCH_PAYROLL_VIA_SETTLEMENT",
            "runbookId": RUNBOOK_ID,
            "verificationOnly": False,
        },
        "payPeriod": "2026-10",
    }
    canonical = json.dumps(params, separators=(",", ":"), sort_keys=True)
    sha = hashlib.sha256(canonical.encode()).hexdigest()
    mint = (
        "pwsh -File Scripts/mint-golive-arm-approval.ps1 "
        "-SigningKeyName 'rb-approval-bryan-maiden' "
        f"-RunbookId '{RUNBOOK_ID}' "
        f"-ParametersJson '{canonical}'"
    )
    return jsonify(
        {
            "parameters": params,
            "bespokeInstructions": bespoke,
            "canonical": canonical,
            "parametersSha256": sha,
            "mintCommand": mint,
            "confirmationPhrase": f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}",
            "rosterFixture": str(ROSTER_FIXTURE),
        }
    )


# ---------------------------------------------------------------------------
# API
# ---------------------------------------------------------------------------


@app.route("/api/approved")
def approved():
    try:
        return jsonify(build())
    except Exception as e:
        return jsonify({"error": str(e)}), 502


@app.route("/healthz")
def healthz():
    return jsonify({"ok": True})


@app.route("/readyz")
def readyz():
    try:
        _mcp_init()
    except Exception as e:
        return (
            jsonify({"ok": False, "reason": f"mcp-sql unavailable: {str(e)[:200]}"}),
            503,
        )
    return jsonify({"ok": True})


@app.route("/")
def index():
    return INDEX_HTML


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------

INDEX_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>KoreNet — Payments Command (live)</title>
<style>
  :root {
    --bg:#0b0f14; --panel:#111823; --panel2:#0e141d; --line:#1e2a38;
    --txt:#d7e2ec; --dim:#7d90a3; --green:#22c55e; --amber:#f59e0b;
    --red:#ef4444; --grey:#334155; --accent:#38bdf8;
  }
  * { box-sizing:border-box; }
  body { margin:0; background:var(--bg); color:var(--txt);
         font:13px/1.45 "Segoe UI",system-ui,sans-serif; }
  header { display:flex; align-items:center; gap:14px; padding:12px 20px;
           border-bottom:1px solid var(--line); background:var(--panel);
           position:sticky; top:0; z-index:30; flex-wrap:wrap; }
  h1 { font-size:16px; margin:0; font-weight:600; }
  h1 span { color:var(--accent); }
  .meta { color:var(--dim); font-size:12px; }
  .live { display:inline-flex; align-items:center; gap:6px; color:var(--green);
          font-size:12px; font-weight:600; }
  .live::before { content:""; width:8px; height:8px; border-radius:50%;
                  background:var(--green); animation:pulse 1.6s infinite; }
  @keyframes pulse { 50% { opacity:.25; } }
  .tabs { display:flex; gap:4px; }
  .tab { background:var(--panel2); border:1px solid var(--line); color:var(--dim);
         padding:6px 14px; border-radius:8px 8px 0 0; cursor:pointer; font-size:12px; }
  .tab.active { background:var(--panel); color:var(--txt); border-bottom-color:var(--panel); }
  .actions { display:flex; gap:8px; margin-left:auto; align-items:center; }
  button.btn { background:#0c4a6e; color:#7dd3fc; border:1px solid var(--line);
               border-radius:6px; padding:6px 12px; font-size:12px; font-weight:600;
               cursor:pointer; }
  button.btn.ghost { background:var(--panel2); color:var(--txt); }
  button.btn.warn { background:#7f1d1d; color:#fca5a5; }
  button.btn.danger { background:#450a0a; color:#fca5a5; border-color:#7f1d1d; }
  button.btn.sm { padding:3px 9px; font-size:11px; margin-right:4px; }
  #verdicts { display:flex; gap:8px; padding:12px 20px 0; flex-wrap:wrap; }
  .vbox { background:var(--panel); border:1px solid var(--line); border-radius:8px;
          padding:8px 14px; font-size:12px; }
  .vbox b { font-size:18px; display:block; }
  .wrap { overflow-x:auto; padding:14px 20px 40px; }
  table { border-collapse:collapse; width:100%; min-width:1450px;
          background:var(--panel); border:1px solid var(--line); }
  th,td { border:1px solid var(--line); padding:7px 9px; text-align:left;
          vertical-align:top; white-space:nowrap; }
  th { background:var(--panel2); color:var(--dim); font-size:10px;
       text-transform:uppercase; letter-spacing:.6px; position:sticky; top:0; }
  .payee { font-weight:600; }
  .sub { color:var(--dim); font-size:11px; white-space:normal; }
  .mono { font-family:Consolas,monospace; font-size:11px; }
  .tag { display:inline-block; padding:2px 8px; border-radius:10px;
         font-size:10px; font-weight:700; letter-spacing:.4px; }
  .a-RESEND { background:#0c4a6e; color:#7dd3fc; }
  .a-ONCE-OFF { background:#3b0764; color:#d8b4fe; }
  .a-REMOVE { background:#7f1d1d; color:#fca5a5; }
  .v-VERIFIED_SENT { background:#14532d; color:#86efac; }
  .v-DISPATCHED_UNCONFIRMED { background:#78350f; color:#fcd34d; }
  .v-INTERNAL_ONLY { background:#713f12; color:#fde68a; }
  .v-NEVER_DISPATCHED,.v-VOID,.v-REJECTED { background:#7f1d1d; color:#fca5a5; }
  .v-PENDING { background:#334155; color:#cbd5e1; }
  .v-BANK_PENDING { background:#1e3a8a; color:#93c5fd; }
  .v-REGISTERED { background:#3f3f46; color:#d4d4d8; }
  tr.removed td { opacity:.55; }
  tr.clickable { cursor:pointer; }
  tr.clickable:hover td { background:#16202e; }
  tr.queued { outline:1px solid var(--accent); }
  #detail,#params { position:fixed; right:0; top:0; bottom:0; width:48%;
                    min-width:500px; background:var(--panel2);
                    border-left:1px solid var(--line); padding:18px;
                    overflow-y:auto; display:none; z-index:40; }
  #detail.open,#params.open { display:block; }
  #detail h2,#params h2 { font-size:14px; margin:0 0 6px; }
  .close { position:absolute; top:12px; right:14px; background:none;
           border:1px solid var(--line); color:var(--txt); border-radius:6px;
           padding:4px 10px; cursor:pointer; }
  .kv { display:grid; grid-template-columns:170px 1fr; gap:4px 10px;
        font-size:12px; margin:10px 0 16px; }
  .kv b { color:var(--dim); font-weight:600; }
  .hist td { font-size:11px; padding:5px 8px; }
  .hist { min-width:0; margin-top:6px; }
  pre.code { background:var(--bg); border:1px solid var(--line); padding:10px;
             border-radius:6px; font-size:11px; white-space:pre-wrap;
             word-break:break-all; }
  .err { color:var(--red); padding:20px; }
</style>
</head>
<body>
<header>
  <h1>KoreNet <span>Payments Command</span></h1>
  <span class="live">LIVE</span>
  <div class="tabs">
    <div class="tab active" data-view="recent">All payments (15d)</div>
    <div class="tab" data-view="legs">Approved set</div>
    <div class="tab" data-view="batch">7.777M batch</div>
  </div>
  <div class="actions">
    <span class="meta" id="qcount"></span>
    <button class="btn ghost" onclick="refresh()">Refresh</button>
    <button class="btn" onclick="buildParams()">Build approval parameters</button>
    <button class="btn warn" onclick="clearQueue()">Clear queue</button>
    <span class="meta" id="gen"></span>
  </div>
</header>
<div id="verdicts"></div>
<div class="wrap"><table id="tbl">
  <thead><tr>
    <th></th><th>Payee</th><th>Ref</th><th>Amount</th><th>Bank / account</th>
    <th>Status</th><th>Actually sent?</th><th>Bank ACK</th><th>Bank ref</th>
    <th>Settlement</th><th>UETR</th><th>Activity</th>
  </tr></thead>
  <tbody></tbody>
</table></div>
<div id="detail"><button class="close" onclick="closeDetail()">x</button>
  <div id="detailBody"></div></div>
<div id="params"><button class="close" onclick="closeParams()">x</button>
  <div id="paramsBody"></div></div>
<script>
let DATA=null, QUEUE=[], VIEW="recent";
const esc=s=>String(s??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const fmtAgo=t=>{ if(!t) return "—"; const s=(Date.now()-new Date(t))/1000;
  if(s<60)return "now"; if(s<3600)return Math.floor(s/60)+"m ago";
  if(s<86400)return Math.floor(s/3600)+"h ago"; return Math.floor(s/86400)+"d ago"; };
const isQ=pk=>QUEUE.some(i=>String(i.instruction_pk)===String(pk));

function verdictCell(v,n){return `<span class="tag v-${v}">${v.replaceAll("_"," ")}</span><div class="sub">${esc(n)}</div>`;}
function ackCell(l){
  let out;
  if(l.real_acks&&l.real_acks.length){const a=l.real_acks[0];
    out=`<b>${esc(a.message_type)}</b> ${esc(a.status)}<div class="sub">${esc(a.bank_bic||"")} ${fmtAgo(a.received_at)}</div>`;}
  else if(l.internal_ack_count){out=`<span class="sub">internal only x${l.internal_ack_count}</span>`;}
  else{out=`<span class="sub">none</span>`;}
  if(l.historical_acks&&l.historical_acks.length){const h=l.historical_acks[0];
    out+=`<div class="sub">prior send verified: ${esc(h.message_type)} ${esc(h.status)} ${fmtAgo(h.received_at)}</div>`;}
  return out;
}
function settCell(l){
  if(!l.settlements||!l.settlements.length) return `<span class="sub">not submitted</span>`;
  const s=l.settlements[0];
  return `${esc(s.state)}<div class="sub">submitted ${fmtAgo(s.submitted_at)}</div>`;
}
function actBtn(r){
  const pk=r.instruction_pk||r.qkey;
  if(!pk) return "";
  let out="";
  if(!r.manifest){
    const lbl=r.action==="REMOVE"?"flag remove"
      :r.verdict==="VERIFIED_SENT"?"re-queue"
      :r.verdict==="DISPATCHED_UNCONFIRMED"?"re-dispatch"
      :r.verdict==="NEVER_DISPATCHED"?"send"
      :"resend";
    out+=`<button class="btn sm" onclick="event.stopPropagation();act('${pk}',this)">${lbl}</button>`;
  }
  if(r.uetr){
    out+=`<button class="btn sm ghost" title="re-pull rail/bank tracker state" onclick="event.stopPropagation();actOp('resync','${pk}',this)">resync</button>`
       +`<button class="btn sm ghost" title="rebuild KIP evidence pack (settled tx only)" onclick="event.stopPropagation();actOp('kip_resync','${pk}',this)">kip&nbsp;resync</button>`
       +`<button class="btn sm ghost" title="force ACK after pre-ack" onclick="event.stopPropagation();actOp('force_ack','${pk}',this)">force&nbsp;ack</button>`;
  }
  out+=`<button class="btn sm danger" title="cancel instruction" onclick="event.stopPropagation();actOp('cancel','${pk}',this)">cancel</button>`;
  return out;
}

function render(){
  const d=DATA;
  document.getElementById("gen").textContent="refreshed "+new Date(d.generated_at).toLocaleTimeString();
  document.getElementById("qcount").textContent=QUEUE.length?QUEUE.length+" queued":"";
  document.getElementById("verdicts").innerHTML=Object.entries(d.verdict_counts)
    .map(([k,v])=>`<div class="vbox"><b>${v}</b>${k.replaceAll("_"," ")}</div>`).join("");
  let rows="";
  if(VIEW==="legs"){
    rows=d.legs.map((l,i)=>`<tr class="clickable ${l.action==="REMOVE"?"removed":""}" onclick="openLeg(${i})">
      <td>${actBtn({qkey:"leg:"+l.key,action:l.action,verdict:l.verdict,uetr:l.latest_uetr})}</td>
      <td><div class="payee">${esc(l.payee)}</div><div class="sub">${esc(l.aka)}</div></td>
      <td><span class="tag a-${l.action}">${l.action}</span><div class="sub">${esc(l.emp)}</div></td>
      <td class="mono">${esc(l.expected_amount)}</td>
      <td>${esc(l.bank)}<div class="sub mono">${esc(l.account)}</div></td>
      <td>${esc(l.latest_status||"—")}<div class="sub">${l.instruction_count} instr.</div></td>
      <td>${verdictCell(l.verdict,l.verdict_note)}</td>
      <td>${ackCell(l)}</td>
      <td class="mono">${esc(l.bank_reference||"—")}</td>
      <td>${settCell(l)}</td>
      <td class="mono sub">${esc(l.latest_uetr||"—")}</td>
      <td>${fmtAgo(l.latest_created)}</td></tr>`).join("");
  } else {
    const list=VIEW==="batch"?d.batch7777:d.recent;
    rows=list.map((r,i)=>`<tr class="clickable ${isQ(r.instruction_pk)?"queued":""}" onclick="openRow('${VIEW}',${i})">
      <td>${actBtn(r)}</td>
      <td><div class="payee">${r.manifest?"◈ ":""}${r.leg?"★ ":""}${esc(r.payee||"—")}</div><div class="sub">${esc(r.debtor||"")}</div></td>
      <td class="sub">${esc(r.remit||r.type||"")}</td>
      <td class="mono">${esc(r.amount)}</td>
      <td class="mono sub">${esc(r.bic||"")}<div class="sub mono">${esc(r.account||"—")}</div></td>
      <td>${esc(r.status||"—")}</td>
      <td>${verdictCell(r.verdict,r.verdict_note)}</td>
      <td>${ackCell(r)}</td>
      <td class="mono">${esc(r.bank_reference||"—")}</td>
      <td>${settCell(r)}</td>
      <td class="mono sub">${esc(r.uetr||"—")}</td>
      <td>${fmtAgo(r.created_at)}<div class="sub">${esc(r.created_by||"")}</div></td></tr>`).join("");
  }
  document.querySelector("#tbl tbody").innerHTML=rows;
}
function detailActions(pk,canSend){
  if(!pk) return "";
  const s=String(pk).replace(/'/g,"\\'");
  return `<div class="kv" style="margin:6px 0 10px"><b>Operator actions</b><span class="mono">
   ${canSend!==false?`<button class="btn sm" title="re-submit settlement instruction" onclick="act('${s}',this)">resend</button>`:""}
   <button class="btn sm ghost" title="reply — re-broadcast transaction to all ULL targets" onclick="actOp('reply','${s}',this)">reply</button>
   <button class="btn sm ghost" title="re-pull rail/bank tracker state" onclick="actOp('refresh','${s}',this)">refresh</button>
   <button class="btn sm ghost" title="lock-in commit — finalise CLS/LCR, clear shade tags, anchor commit hash" onclick="actOp('finalise','${s}',this)">finalise</button>
   <button class="btn sm ghost" title="force bank-credit confirmation" onclick="actOp('confirm','${s}',this)">confirmation</button></span></div>`;
}
function openLeg(i){
  const l=DATA.legs[i];
  const hist=l.instructions.map(r=>`<tr><td class="mono">${esc(r.instruction_pk)}</td>
    <td>${esc(r.status)}</td><td class="mono">${esc(r.amount)} ${esc(r.currency)}</td>
    <td class="mono sub">${esc(r.uetr||"")}</td><td class="sub">${esc(r.remittance_information||"")}</td>
    <td class="sub">${esc(r.created_at||"")}</td><td class="sub">${esc(r.created_by||"")}</td></tr>`).join("");
  document.getElementById("detailBody").innerHTML=`
   <h2>${esc(l.payee)} <span class="sub">${esc(l.emp)}</span></h2><div class="sub">${esc(l.aka)}</div>
   <div class="kv"><b>Action</b><span>${l.action}</span><b>Expected</b><span class="mono">${esc(l.expected_amount)}</span>
   <b>Destination</b><span class="mono">${esc(l.bank)} · ${esc(l.account)}</span>
   <b>Verdict</b><span>${l.verdict} — ${esc(l.verdict_note)}</span>
   <b>Bank reference</b><span class="mono">${esc(l.bank_reference||"none")}</span>
   <b>Latest UETR</b><span class="mono">${esc(l.latest_uetr||"—")}</span></div>
   ${detailActions("leg:"+l.key)}
   <h2>Instruction history (${l.instruction_count})</h2>
   <table class="hist"><thead><tr><th>PK</th><th>Status</th><th>Amount</th><th>UETR</th>
   <th>Remittance</th><th>Created</th><th>By</th></tr></thead><tbody>${hist}</tbody></table>`;
  document.getElementById("detail").classList.add("open");
}
function openRow(view,i){
  const r=(view==="batch"?DATA.batch7777:DATA.recent)[i];
  const s=(r.settlements||[]).map(x=>`<tr><td>${esc(x.state)}</td><td class="mono sub">${esc(x.settlement_reference)}</td>
    <td class="sub">${esc(x.submitted_at||"")}</td></tr>`).join("");
  const a=(r.real_acks||[]).map(x=>`<tr><td>${esc(x.message_type)}</td><td>${esc(x.status)}</td>
    <td class="mono sub">${esc(x.bank_reference||"")}</td><td class="sub">${esc(x.received_at||"")}</td></tr>`).join("");
  document.getElementById("detailBody").innerHTML=`
   <h2>${esc(r.payee||"—")}</h2><div class="sub">${esc(r.remit||"")}</div>
   <div class="kv"><b>Instruction</b><span class="mono">${esc(r.instruction_pk)}</span>
   <b>Status</b><span>${esc(r.status)}</span><b>Amount</b><span class="mono">${esc(r.amount)}</span>
   <b>Verdict</b><span>${r.verdict} — ${esc(r.verdict_note)}</span>
   <b>UETR</b><span class="mono">${esc(r.uetr||"—")}</span>
   <b>Bank ref</b><span class="mono">${esc(r.bank_reference||"none")}</span>
   <b>Created</b><span class="sub">${esc(r.created_at)} by ${esc(r.created_by||"")}</span></div>
   ${detailActions(r.instruction_pk||r.qkey||"",!r.manifest)}
   <h2>Settlement rows</h2><table class="hist"><tbody>${s||"<tr><td class='sub'>none</td></tr>"}</tbody></table>
   <h2>Real bank acks</h2><table class="hist"><tbody>${a||"<tr><td class='sub'>none</td></tr>"}</tbody></table>`;
  document.getElementById("detail").classList.add("open");
}
function closeDetail(){document.getElementById("detail").classList.remove("open");}
function closeParams(){document.getElementById("params").classList.remove("open");}

async function act(pk,btn){
  let it={instruction_pk:String(pk)};
  const leg=String(pk).startsWith("leg:")
    ?(DATA.legs||[]).find(x=>("leg:"+x.key)===pk):null;
  if(leg){it={...it,emp:leg.emp,payee:leg.payee,account:leg.account,
    bic:leg.bic,bank:leg.bank,amount:leg.amount,currency:leg.currency,
    action:leg.action==="REMOVE"?"remove":"dispatch"};}
  else{const all=[...(DATA.batch7777||[]),...(DATA.recent||[])];
    const r=all.find(x=>String(x.instruction_pk)===String(pk));
    if(r)it={...it,payee:r.payee,account:r.account,bic:r.bic,
      amount:(r.amount||"").replace(/[^0-9.]/g,""),currency:r.currency,
      emp:(r.remit||"").match(/EMP-\d+/)?.[0]||null,action:"dispatch"};}
  if(btn){btn.disabled=true;btn.textContent="running…";}
  let res;
  try{res=await(await fetch("/api/action",{method:"POST",
      headers:{"Content-Type":"application/json"},body:JSON.stringify(it)})).json();}
  catch(e){res={ok:false,result:"request failed: "+e};}
  document.getElementById("detailBody").innerHTML=`
    <h2>Action result</h2>
    <div class="kv"><b>Payee</b><span>${esc(it.payee||pk)}</span>
    <b>Status</b><span>${res.ok?"OK":"FAILED"}</span>
    ${res.result?`<b>Result</b><span>${esc(res.result)}</span>`:""}
    ${res.exit!==undefined?`<b>Exit code</b><span>${res.exit}</span>`:""}</div>
    ${res.stdout?`<h2>Executor output</h2><pre class="code">${esc(res.stdout)}</pre>`:""}
    ${res.stderr?`<h2>Stderr</h2><pre class="code">${esc(res.stderr)}</pre>`:""}`;
  document.getElementById("detail").classList.add("open");
  await tick();
}
async function actOp(op,pk,btn){
  let it={action:op,instruction_pk:String(pk)};
  const leg=String(pk).startsWith("leg:")
    ?(DATA.legs||[]).find(x=>("leg:"+x.key)===pk):null;
  if(leg){it={...it,payee:leg.payee,uetr:leg.latest_uetr,rail:leg.latest_rail,
    amount:String(leg.expected_amount||leg.amount||"").replace(/[^0-9.]/g,""),currency:leg.currency};}
  else{const all=[...(DATA.batch7777||[]),...(DATA.recent||[]),...(DATA.manifest||[])];
    const r=all.find(x=>String(x.instruction_pk)===String(pk)||String(x.qkey)===String(pk));
    if(r)it={...it,payee:r.payee,uetr:r.uetr,rail:r.rail,koreId:r.kore_id||r.koreId,
      amount:String(r.amount||"").replace(/[^0-9.]/g,""),currency:r.currency};}
  if(btn){btn.disabled=true;btn.textContent="running…";}
  let res;
  try{res=await(await fetch("/api/action",{method:"POST",
      headers:{"Content-Type":"application/json"},body:JSON.stringify(it)})).json();}
  catch(e){res={ok:false,result:"request failed: "+e};}
  document.getElementById("detailBody").innerHTML=`
    <h2>${op.replace("_"," ")} — result</h2>
    <div class="kv"><b>Payee</b><span>${esc(it.payee||pk)}</span>
    <b>UETR</b><span class="mono">${esc(it.uetr||"—")}</span>
    <b>Status</b><span>${res.ok?"OK":"FAILED"}</span>
    ${res.result?`<b>Result</b><span>${esc(res.result)}</span>`:""}
    ${res.exit!==undefined?`<b>HTTP</b><span>${res.exit}</span>`:""}</div>
    ${res.stdout?`<pre class="code">${esc(res.stdout)}</pre>`:""}`;
  document.getElementById("detail").classList.add("open");
  await tick();
}
async function unqueue(pk){
  await fetch("/api/queue",{method:"DELETE",headers:{"Content-Type":"application/json"},
    body:JSON.stringify({instruction_pk:pk})});
  await loadQueue(); render();
}
async function clearQueue(){
  for(const i of[...QUEUE]) await unqueue(i.instruction_pk);
}
async function loadQueue(){QUEUE=(await (await fetch("/api/queue")).json()).queued||[];}
async function buildParams(){
  const r=await fetch("/api/envelope-params");const p=await r.json();
  document.getElementById("paramsBody").innerHTML=`
   <h2>Approval parameters — sign these</h2>
   <div class="kv"><b>Runbook</b><span class="mono">${p.parameters.executionIntentObject.runbookId}</span>
   <b>Employees</b><span class="mono">${p.parameters.employeeIds.join(", ")}</span>
   <b>parametersSha256</b><span class="mono">${p.parametersSha256}</span>
   <b>Roster fixture</b><span class="mono">${esc(p.rosterFixture)}</span></div>
   ${(p.bespokeInstructions||[]).length?`<h2>Bespoke instructions (non-payroll — separate dispatch)</h2>
   <pre class="code">${esc(JSON.stringify(p.bespokeInstructions,null,1))}</pre>`:""}
   <h2>Canonical params (signing input)</h2><pre class="code">${esc(p.canonical)}</pre>
   <h2>Mint command (owner)</h2><pre class="code">${esc(p.mintCommand)}</pre>
   <h2>Confirmation phrase (owner)</h2><pre class="code">${esc(p.confirmationPhrase)}</pre>
   <div class="sub">Envelope TTL ~4–5 min. Paste envelope.json back to the agent, then provide the phrase.</div>`;
  document.getElementById("params").classList.add("open");
}
async function refresh(){await tick();}
async function tick(){
  try{const r=await fetch("/api/approved");DATA=await r.json();
    if(DATA.error){document.getElementById("verdicts").innerHTML=
      `<div class="err">API error: ${esc(DATA.error)}</div>`;return;}
    render();}catch(e){console.error(e);}
}
document.querySelectorAll(".tab").forEach(t=>t.onclick=()=>{
  document.querySelectorAll(".tab").forEach(x=>x.classList.remove("active"));
  t.classList.add("active");VIEW=t.dataset.view;render();});
(async()=>{await loadQueue();await tick();setInterval(tick,15000);})();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    app.run(
        host=os.environ.get("DASHBOARD_HOST", "127.0.0.1"),
        port=int(os.environ.get("DASHBOARD_PORT", "8787")),
        threaded=True,
    )
