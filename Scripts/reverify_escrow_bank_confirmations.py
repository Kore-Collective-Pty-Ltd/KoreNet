# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""Re-verify BankCreditConfirmed on UNCONFIRMED escrows — RB follow-up check.

Sweeps EscrowSettlements rows marked FinalStatus='SETTLED' with
BankCreditConfirmed=true and checks each UETR against real inbound bank
evidence (bank_ack / inward_confirmations / settlement_confirmation /
inward_statement_entries / swift-gpi credited).

A row confirmed only by self-attestation (release script populated the
BankCreditConfirmation from its own data) has no such evidence and is
flagged SELF_ATTESTED — the escrow row is left untouched; the verdict lands
in public.audit_trail as `BankCreditReverification` and in a JSON report.

Usage:
  python Scripts/reverify_escrow_bank_confirmations.py [--hours N] [--all]
      [--report PATH] [--no-audit]

Env: KORENET_SQL_CONNECTION_STRING.
Exit code: 0 = every confirmed row re-verified against bank evidence;
           2 = one or more SELF_ATTESTED rows; 1 = runtime failure.
"""
import json
import os
import sys
import urllib.request
import urllib.parse
import uuid
from datetime import datetime, timezone

import sys as _sqle_sys, pathlib as _sqle_plib
for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
    if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
        _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                      try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                      sql_errors as _sql_errors)  # noqa: E402
from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                      try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                      sql_errors as _sql_errors)  # noqa: E402

_ADO_MAP = {"host": "host", "server": "host", "port": "port",
            "database": "dbname", "username": "user", "user id": "user",
            "userid": "user", "password": "password", "pwd": "password",
            "ssl mode": "sslmode", "sslmode": "sslmode",
            "trust server certificate": "trust_server_certificate"}


def _normalize_dsn(raw: str) -> str:
    """ADO.NET-style connstrings → libpq keyword format."""
    if ";" not in raw:
        return raw
    parts = {}
    for seg in raw.split(";"):
        if "=" not in seg:
            continue
        k, v = seg.split("=", 1)
        k = k.strip().lower()
        if k in _ADO_MAP and v.strip():
            parts[_ADO_MAP[k]] = v.strip()
    if "sslmode" in parts:
        parts["sslmode"] = parts["sslmode"].lower()
    def _q(v: str) -> str:
        return "'" + v.replace("\\", "\\\\").replace("'", "\\'") + "'"
    return " ".join(f"{k}={_q(v)}" for k, v in parts.items() if v)


GPI_STATUS = os.environ.get(
    "GPI_STATUS_URL",
    "http://korenet-swift-gpi.korenet.svc.cluster.local:8080/api/gpi/status")

_EVIDENCE_SQL = {
    "bank_ack": "SELECT TOP 1 1 FROM settlement.bank_ack WHERE TRY_CONVERT(NVARCHAR(MAX), payment_id)=%(u)s ",
    "settlement_confirmation": "SELECT TOP 1 1 FROM settlement.settlement_confirmation WHERE TRY_CONVERT(NVARCHAR(MAX), payment_id)=%(u)s ",
    "inward_confirmations": "SELECT TOP 1 1 FROM settlement.inward_confirmations WHERE TRY_CONVERT(NVARCHAR(MAX), uetr)=%(u)s ",
    "statement_entries": ("SELECT 1 FROM settlement.inward_statement_entries "
                          "WHERE TRY_CONVERT(NVARCHAR(MAX), uetr)=%(u)s OR narrative LIKE %(l)s "),
}


def evidence_for(uetr: str, conn) -> dict:
    if not uetr:
        return {}
    cur = conn.cursor()
    hits = {}
    for name, sql in _EVIDENCE_SQL.items():
        try:
            cur.execute(sql, {"u": uetr, "l": f"%{uetr}%"})
            if cur.fetchone():
                hits[name] = True
        except Exception:
            conn.rollback()
    try:
        req = urllib.request.Request(
            f"{GPI_STATUS}/{urllib.parse.quote(uetr, safe='')}",
            headers={"x-correlation-id": uetr})
        with urllib.request.urlopen(req, timeout=15) as r:
            doc = json.loads(r.read().decode())
            if doc.get("credited"):
                hits["gpi_credited"] = True
    except Exception:
        pass
    return hits


def main() -> int:
    hours = None
    if "--hours" in sys.argv:
        hours = int(sys.argv[sys.argv.index("--hours") + 1])
    elif "--all" not in sys.argv:
        hours = 24
    report_path = next(
        (sys.argv[i + 1] for i, a in enumerate(sys.argv)
         if a == "--report" and i + 1 < len(sys.argv)), None)
    write_audit = "--no-audit" not in sys.argv

    conn = _sql_connect(_normalize_dsn(_sql_connstr("KORENET_SQL_CONNECTION_STRING")))
    cur = conn.dict_cursor()
    sql = ('''SELECT "EscrowId","Uetr","Amount","Currency","InitiatedAt",
                     "BankInstructionReference"
              FROM "EscrowSettlements"
              WHERE "FinalStatus"='SETTLED' AND "BankCreditConfirmed"''')
    if hours:
        sql += " AND \"InitiatedAt\" > now() - interval '%s hours'" % hours
    sql += ' ORDER BY "InitiatedAt"'
    cur.execute(sql)
    rows = [dict(r) for r in cur.fetchall()]
    print(f"checking {len(rows)} SETTLED+confirmed escrows "
          f"(window={'all' if not hours else f'{hours}h'})", flush=True)

    results = []
    audit_cur = conn.cursor()
    for i, row in enumerate(rows, 1):
        hits = evidence_for(row["Uetr"] or "", conn)
        verdict = "BANK_CONFIRMED" if hits else "SELF_ATTESTED"
        results.append({
            "escrowId": row["EscrowId"], "uetr": row["Uetr"],
            "amount": float(row["Amount"]), "currency": row["Currency"],
            "bankInstructionReference": row["BankInstructionReference"],
            "verdict": verdict, "evidence": sorted(hits.keys()),
        })
        if write_audit:
            audit_cur.execute(
                '''INSERT INTO dbo.audit_trail (id, action, entity_id, details, module, timestamp)
                   VALUES (?, ?, ?, ?, ?, ?)''',
                (f"ID-REV-{uuid.uuid4().hex}", "BankCreditReverification",
                 row["EscrowId"],
                 json.dumps({"uetr": row["Uetr"], "verdict": verdict,
                             "evidence": sorted(hits.keys()),
                             "note": "bank evidence re-check — UNCONFIRMED row's "
                                     "BankCreditConfirmed re-verified",
                             "checkedAt": datetime.now(timezone.utc).isoformat()}),
                 "reverify-escrow-bank-confirmations",
                 datetime.now(timezone.utc).isoformat()))
        if i % 25 == 0 or i == len(rows):
            so_far = {"bank_confirmed": sum(1 for r in results if r["verdict"] == "BANK_CONFIRMED"),
                      "self_attested": sum(1 for r in results if r["verdict"] == "SELF_ATTESTED")}
            print(f"progress {i}/{len(rows)} {so_far}", flush=True)
    if write_audit:
        conn.commit()

    confirmed = [r for r in results if r["verdict"] == "BANK_CONFIRMED"]
    overstated = [r for r in results if r["verdict"] == "SELF_ATTESTED"]
    out = {
        "runbookId": "RB-ESCROW-REVERIFY-001",
        "checkedAt": datetime.now(timezone.utc).isoformat(),
        "checked": len(results), "bankConfirmed": len(confirmed),
        "selfAttested": len(overstated),
        "overstatedRows": overstated,
        "results": results,
    }
    path = report_path or os.path.join(
        os.path.dirname(__file__), os.pardir, "deployments",
        "payroll_settlement",
        f"reverification-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        json.dump(out, fh, indent=2, default=str)
    print(json.dumps({k: v for k, v in out.items()
                      if k not in ("results", "overstatedRows")}))
    print("report:", path)
    conn.close()
    return 2 if overstated else 0


if __name__ == "__main__":
    sys.exit(main())
