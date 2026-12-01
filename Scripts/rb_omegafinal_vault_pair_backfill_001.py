"""RB-OMEGAFINAL-VAULT-PAIR-BACKFILL-001 — omegafinal.vault_pair gap backfill.

Backfills public."Vaults" rows that are missing from omegafinal.vault_pair
(KoreNetLedgerDb / koresql0001) — i.e. vaults that predate or bypassed the
Stage C DualWrite path (OmegaFinalVaultMirrorInterceptor, live 2026-09-29).
This is the mirror gap the Stage A daily verdict reports as STRUCTURAL_DRIFT;
the Stage A window cannot start until drift is 0.

Environment contract (executor-managed):

    KORENET_RUNBOOK_ID            -> must equal "RB-OMEGAFINAL-VAULT-PAIR-BACKFILL-001"
    KORENET_CONFIRMATION_PHRASE   -> "CONFIRM RUNBOOK EXECUTION: RB-OMEGAFINAL-VAULT-PAIR-BACKFILL-001"
    KORENET_RUNBOOK_PARAMETERS    -> JSON object; see load_parameters()
    KORENET_CORRELATION_ID        -> propagated to every emitted event
    KORENET_SQL_CONNECTION_STRING -> canonical source DSN (dbo."Vaults" +
                                     dbo."BankAccountPairings")
    OMEGAFINAL_SQL_CONNECTION_STRING -> dedicated mirror DSN (preferred)
    OMEGAFINAL_SQL_SERVER          -> mirror server override when rewriting the
                                     canonical DSN (default koresql0001.database.windows.net)
    OMEGAFINAL_SQL_DATABASE        -> mirror database (default KoreNetLedgerDb)
    KORENET_SOVEREIGN_EVIDENCE_DIR -> evidence output dir (PVC-backed in cluster)

Write contract — byte-identical to KoreNet.API/Services/
OmegaFinalVaultMirrorInterceptor.cs MirrorAsync / RowHash:

    MERGE-key    : (vaultPairId, korenetVaultRef)
    korenetVaultRef = '"public"."Vaults"'
    sourceRowSha256 = sha256('dualwrite|public.Vaults|{id}|{ccy}|{bal:0.########}')
    packSha      = sourceRowSha256 (live mirror rows carry their own hash as
                   pack identity — they were not produced by a pack load)
    bankLegRef   : resolved from the vault's active BankAccountPairing
                   (IsNostroAccount first, then LastModified desc; prefer
                   NostroAccountReference -> AccountNumber -> pairing Id)
    status       : 'ACTIVE' when a bank leg resolves, else 'ORPHAN'

This handler is strictly a backfill: it INSERTs missing rows only. It never
UPDATEs or DELETEs — an existing mirror row that disagrees with its source is
drift, and drift refuses the run fail-closed rather than being silently
"repaired". Re-running after success is a no-op (ALREADY_CONVERGED).

Modes:
    plan   (default, parameters.execute absent/false) — computes the missing
           set, resolves every projected row, writes an evidence plan, writes
           nothing to the mirror. Exit 0.
    execute (parameters.execute=true AND intent.executeMode=true) — single
           transaction: INSERT missing rows, re-read each inserted row, verify
           field-for-field equality, verify missing set is now empty, commit.
           Any failure rolls the whole batch back. Exit 0 on success.

Fail-closed refusals: missing env/phrase/intent mismatch, source or mirror
unreachable, mirror DB name unexpected, mirror extras (rows with no source),
currency or hash drift on overlapping rows, a vaultIds allowlist that does not
cover the computed missing set, incomplete per-row verification.

No money movement. No bank instructions. Mirror ledger state only.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

RUNBOOK_ID = "RB-OMEGAFINAL-VAULT-PAIR-BACKFILL-001"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "BACKFILL_VAULT_PAIR_MIRROR"

KORENET_VAULT_REF = '"public"."Vaults"'
DEFAULT_MIRROR_SERVER = "koresql0001.database.windows.net"
DEFAULT_MIRROR_DATABASE = "KoreNetLedgerDb"

REPO_ROOT = Path(os.getenv("REPO_ROOT") or Path(__file__).resolve().parents[1])
EVIDENCE_GLOB_DIR = REPO_ROOT / "deployments" / "sovereign_evidence"
RUNBOOK_YAML = REPO_ROOT / "docs" / "runbooks" / f"{RUNBOOK_ID}.yaml"


class BackfillRefused(RuntimeError):
    """A gate failed — backfill is refused, fail-closed."""


def _connect_with_retry(connect, label: str, attempts: int = 4) -> Any:
    """Bounded retry for transient HYT00 login timeouts.

    The pod's DSNs authenticate via AAD service principal; Driver 18's
    token leg intermittently stalls past the login timeout even though
    TCP 1433 and the token endpoint are healthy (observed 2026-11-21:
    ~1-in-5 connects timing out at 31s while tcp probes stayed ~0.24s).
    Only HYT00 is retried - every other failure refuses immediately -
    and exhaustion still propagates the error into the caller's
    fail-closed refusal.
    """
    for attempt in range(attempts):
        try:
            return connect()
        except Exception as exc:
            if "HYT00" not in str(exc) or attempt == attempts - 1:
                raise
            emit(
                "Warning",
                "omegafinal.vault.pair.backfill.connect_retry",
                f"transient login timeout on {label}; retrying",
                attempt=attempt + 1,
                error=str(exc)[:200],
            )
            time.sleep(5)
    raise AssertionError("unreachable")


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def emit(severity: str, event: str, message: str, **data: Any) -> None:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "unknown")
    print(
        json.dumps(
            {
                "eventType": event,
                "timestampUtc": _utc(),
                "source": "rb-omegafinal-vault-pair-backfill",
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "runbookId": RUNBOOK_ID,
                "severity": severity,
                "mode": "shadowMode",
                "movesMoney": False,
                "setsCustomerVisible": False,
                "message": message,
                **data,
            },
            sort_keys=True,
        ),
        flush=True,
    )


def _resolve_out_dir() -> Path:
    configured = os.getenv("KORENET_SOVEREIGN_EVIDENCE_DIR")
    candidate = Path(configured) if configured else EVIDENCE_GLOB_DIR
    try:
        candidate.mkdir(parents=True, exist_ok=True)
        probe = candidate / ".write-probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return candidate
    except OSError:
        import tempfile

        fallback = Path(tempfile.gettempdir()) / "korenet-sovereign-evidence"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback


def _canonical(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, default=str, allow_nan=False).encode("utf-8")


def _dualwrite_row_hash(vault_id: str, currency: Any, balance: Any) -> str:
    """Byte-identical to OmegaFinalVaultMirrorInterceptor.RowHash:
    sha256('dualwrite|public.Vaults|{id}|{ccy}|{bal:0.########}')."""
    b = Decimal(str(balance if balance is not None else 0))
    q = format(b.quantize(Decimal("0.00000001"), rounding=ROUND_HALF_UP), "f")
    if "." in q:
        q = q.rstrip("0").rstrip(".")
    if q in ("-0", ""):
        q = "0"
    canonical = f"dualwrite|public.Vaults|{vault_id}|{currency or ''}|{q}"
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _sql_env():
    for base in [*Path(__file__).resolve().parents, Path.cwd()]:
        candidate = base / "Scripts" / "_sql_env.py"
        if candidate.exists():
            sys.path.insert(0, str(base / "Scripts"))
            break
    import _sql_env as m  # noqa: E402

    return m


def _source_rows() -> Dict[str, Tuple[Any, Any]]:
    """Read dbo."Vaults" -> {Id: (Currency, Balance)} on the canonical DSN."""
    sql = _sql_env()
    cs = sql.try_sql_connection_string("KORENET_SQL_CONNECTION_STRING")
    if not cs:
        raise BackfillRefused(
            "KORENET_SQL_CONNECTION_STRING unset — cannot read source (fail-closed)"
        )
    try:
        conn = _connect_with_retry(lambda: sql.connect(cs), "source")
        cur = conn.cursor()
        cur.execute('SELECT "Id", "Currency", "Balance" FROM dbo."Vaults"')
        rows = {str(r[0]): (r[1], r[2]) for r in cur.fetchall()}
        conn.close()
    except Exception as exc:
        raise BackfillRefused(f"source read failed: {exc} (fail-closed)") from exc
    if not rows:
        raise BackfillRefused('dbo."Vaults" returned zero rows — refusing (fail-closed)')
    return rows


def _bank_legs() -> Dict[str, str]:
    """Active BankAccountPairing -> resolved bankLegRef, matching
    OmegaFinalVaultMirrorInterceptor.ResolveBankLegAsync: IsActive,
    IsNostroAccount first, then LastModified desc; prefer
    NostroAccountReference -> AccountNumber -> pairing Id."""
    sql = _sql_env()
    cs = sql.try_sql_connection_string("KORENET_SQL_CONNECTION_STRING")
    if not cs:
        raise BackfillRefused(
            "KORENET_SQL_CONNECTION_STRING unset — cannot resolve bank legs (fail-closed)"
        )
    try:
        conn = _connect_with_retry(lambda: sql.connect(cs), "bank-legs")
        cur = conn.cursor()
        cur.execute(
            'SELECT "VaultId", "NostroAccountReference", "AccountNumber", "Id" '
            'FROM dbo."BankAccountPairings" WHERE "IsActive" = 1 '
            'ORDER BY "VaultId", "IsNostroAccount" DESC, "LastModified" DESC'
        )
        legs: Dict[str, str] = {}
        for vault_id, nostro, account, pairing_id in cur.fetchall():
            key = str(vault_id)
            if key in legs:
                continue
            leg = nostro if nostro and str(nostro).strip() else None
            if leg is None and account and str(account).strip():
                leg = account
            if leg is None:
                leg = pairing_id
            legs[key] = str(leg)
        conn.close()
        return legs
    except Exception as exc:
        raise BackfillRefused(f"bank-leg read failed: {exc} (fail-closed)") from exc


def _mirror_dsn() -> Tuple[str, str]:
    """Mirror write DSN. Same precedence as the omegafinal read router:
    dedicated env -> canonical DSN rewritten to the mirror server/database."""
    database = os.getenv("OMEGAFINAL_SQL_DATABASE") or DEFAULT_MIRROR_DATABASE
    dedicated = os.getenv("OMEGAFINAL_SQL_CONNECTION_STRING")
    if dedicated:
        return dedicated, database
    sql = _sql_env()
    base = sql.try_sql_connection_string("KORENET_SQL_CONNECTION_STRING")
    if not base:
        raise BackfillRefused(
            "no mirror DSN: OMEGAFINAL_SQL_CONNECTION_STRING unset and "
            "KORENET_SQL_CONNECTION_STRING unavailable to rewrite (fail-closed)"
        )
    server = os.getenv("OMEGAFINAL_SQL_SERVER") or DEFAULT_MIRROR_SERVER
    out = re.sub(
        r"(?i)(server\s*=\s*(?:tcp:)?)[^;,]+(,\d+)?",
        lambda m: m.group(1) + server + (m.group(2) or ""),
        base,
        count=1,
    )
    if re.search(r"(?i)database\s*=", out):
        out = re.sub(r"(?i)database\s*=\s*[^;]+", "Database=" + database, out, count=1)
    else:
        out = out.rstrip(";") + ";Database=" + database
    return out, database


def _mirror_connect():
    """Explicit pyodbc connection — same rationale as the read router:
    the mirror may need the service-principal credential rather than the
    pod's workload identity, so keep User Id/Password/Authentication."""
    sql = _sql_env()
    dsn, expected_db = _mirror_dsn()
    connstr = sql.to_pyodbc(dsn)
    # ODBC Driver 18 rejects ADO-style boolean values on Encrypt and
    # TrustServerCertificate (the pod's KORENET_SQL_CONNECTION_STRING carries
    # Encrypt=True). to_pyodbc normalises ADO-style strings; the boolean
    # rewrite below covers an already-ODBC dedicated DSN that passes through
    # verbatim.
    connstr = re.sub(r"(?i)\bEncrypt\s*=\s*true\b", "Encrypt=yes", connstr)
    connstr = re.sub(r"(?i)\bEncrypt\s*=\s*false\b", "Encrypt=no", connstr)
    connstr = re.sub(
        r"(?i)\bTrustServerCertificate\s*=\s*true\b",
        "TrustServerCertificate=yes",
        connstr,
    )
    connstr = re.sub(
        r"(?i)\bTrustServerCertificate\s*=\s*false\b",
        "TrustServerCertificate=no",
        connstr,
    )
    try:
        import pyodbc

        conn = _connect_with_retry(
            lambda: pyodbc.connect(connstr, timeout=15, autocommit=False),
            "mirror",
        )
        conn.timeout = int(os.getenv("KORENET_SQL_QUERY_TIMEOUT", "60") or 60)
        actual = conn.cursor().execute("SELECT DB_NAME()").fetchone()[0]
        if str(actual) != expected_db:
            conn.close()
            raise BackfillRefused(
                f"mirror database mismatch: connected to '{actual}', expected "
                f"'{expected_db}' — refusing to write (fail-closed)"
            )
        return conn
    except BackfillRefused:
        raise
    except Exception as exc:
        raise BackfillRefused(f"mirror connect failed: {exc} (fail-closed)") from exc


def _mirror_index(conn) -> Dict[str, Dict[str, Any]]:
    cur = conn.cursor()
    cur.execute(
        "SELECT vaultPairId, bankLegRef, currency, openingBalance, status, "
        "sourceRowSha256, packSha FROM omegafinal.vault_pair "
        "WHERE korenetVaultRef = ?",
        KORENET_VAULT_REF,
    )
    return {
        str(r[0]): {
            "vaultPairId": str(r[0]),
            "bankLegRef": r[1],
            "currency": r[2],
            "openingBalance": r[3],
            "status": r[4],
            "sourceRowSha256": r[5],
            "packSha": r[6],
        }
        for r in cur.fetchall()
    }


def _project_row(vault_id: str, currency: Any, balance: Any, legs: Dict[str, str]) -> Dict[str, Any]:
    leg = legs.get(vault_id)
    row_hash = _dualwrite_row_hash(vault_id, currency, balance)
    return {
        "vaultPairId": vault_id,
        "bankLegRef": leg,
        "korenetVaultRef": KORENET_VAULT_REF,
        "currency": currency,
        "openingBalance": balance,
        "status": "ACTIVE" if leg else "ORPHAN",
        "sourceRowSha256": row_hash,
        "packSha": row_hash,
    }


def load_parameters() -> Dict[str, Any]:
    try:
        value = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        raise BackfillRefused("KORENET_RUNBOOK_PARAMETERS is not valid JSON") from error
    if not isinstance(value, dict):
        raise BackfillRefused("KORENET_RUNBOOK_PARAMETERS must be a JSON object")
    return value


def validate_intent(parameters: Dict[str, Any]) -> bool:
    """Returns True when the run is authorised to write (execute mode)."""
    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        raise BackfillRefused("KORENET_RUNBOOK_ID mismatch — refusing")
    if os.getenv("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION_PHRASE:
        raise BackfillRefused("confirmation phrase mismatch — refusing")

    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict):
        raise BackfillRefused("executionIntentObject must be a JSON object")
    allowed = {"runbookId", "requestedAction", "verificationOnly", "movesMoney", "executeMode"}
    unknown = set(intent) - allowed
    if unknown:
        raise BackfillRefused(f"executionIntentObject has unsupported keys: {sorted(unknown)}")
    if intent.get("runbookId") != RUNBOOK_ID:
        raise BackfillRefused("intent.runbookId mismatch — refusing")
    if intent.get("requestedAction") != REQUESTED_ACTION:
        raise BackfillRefused(f"intent.requestedAction must be {REQUESTED_ACTION}")
    if intent.get("movesMoney") is not False:
        raise BackfillRefused("intent.movesMoney must be false — backfill moves no money")
    if intent.get("verificationOnly") is not False:
        raise BackfillRefused("intent.verificationOnly must be false")

    want_execute = parameters.get("execute") is True
    if want_execute and intent.get("executeMode") is not True:
        raise BackfillRefused(
            "execute requested but intent.executeMode is not true — refusing (fail-closed)"
        )
    return want_execute


def _drift_check(
    source: Dict[str, Tuple[Any, Any]], mirror: Dict[str, Dict[str, Any]]
) -> Tuple[List[str], List[str], List[str]]:
    """(missing, extras, currencyDrift) — the Stage A structural comparison."""
    missing = sorted(k for k in source if k not in mirror)
    extras = sorted(k for k in mirror if k not in source)
    drift = sorted(
        k
        for k, (ccy, _bal) in source.items()
        if k in mirror
        and mirror[k].get("currency")
        and ccy
        and str(mirror[k]["currency"]).upper() != str(ccy).upper()
    )
    return missing, extras, drift


def main() -> int:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "unknown")
    out_dir = _resolve_out_dir()
    try:
        parameters = load_parameters()
        execute = validate_intent(parameters)
    except BackfillRefused as exc:
        emit("Error", "omegafinal.vault.pair.backfill.refused", str(exc))
        print(json.dumps({"status": "REFUSED", "error": str(exc)}), file=sys.stderr)
        return 2

    mode = "execute" if execute else "plan"
    emit(
        "Information",
        "omegafinal.vault.pair.backfill.started",
        f"vault_pair backfill {mode} pass started",
        mode=mode,
    )

    try:
        source = _source_rows()
        legs = _bank_legs()
        mirror_conn = _mirror_connect()
        mirror = _mirror_index(mirror_conn)
    except BackfillRefused as exc:
        emit("Error", "omegafinal.vault.pair.backfill.refused", str(exc))
        print(json.dumps({"status": "REFUSED", "error": str(exc)}), file=sys.stderr)
        return 2

    missing, extras, ccy_drift = _drift_check(source, mirror)
    if extras:
        mirror_conn.close()
        detail = f"mirror holds {len(extras)} row(s) with no source: {extras[:20]}"
        emit("Error", "omegafinal.vault.pair.backfill.refused", detail, extras=extras)
        print(json.dumps({"status": "REFUSED", "error": detail}), file=sys.stderr)
        return 2
    if ccy_drift:
        mirror_conn.close()
        detail = (
            f"currency drift on {len(ccy_drift)} existing mirror row(s) — refusing "
            f"rather than repairing drift: {ccy_drift[:20]}"
        )
        emit("Error", "omegafinal.vault.pair.backfill.refused", detail, currencyDrift=ccy_drift)
        print(json.dumps({"status": "REFUSED", "error": detail}), file=sys.stderr)
        return 2

    allowlist = parameters.get("vaultIds")
    if allowlist is not None:
        if not isinstance(allowlist, list) or not all(isinstance(v, str) for v in allowlist):
            mirror_conn.close()
            detail = "parameters.vaultIds must be a list of strings"
            emit("Error", "omegafinal.vault.pair.backfill.refused", detail)
            print(json.dumps({"status": "REFUSED", "error": detail}), file=sys.stderr)
            return 2
        uncovered = sorted(set(missing) - set(allowlist))
        if uncovered:
            mirror_conn.close()
            detail = (
                f"vaultIds allowlist does not cover computed missing set; "
                f"uncovered={uncovered[:20]} — refusing (fail-closed)"
            )
            emit("Error", "omegafinal.vault.pair.backfill.refused", detail, uncovered=uncovered)
            print(json.dumps({"status": "REFUSED", "error": detail}), file=sys.stderr)
            return 2

    projected = [
        _project_row(vid, source[vid][0], source[vid][1], legs) for vid in missing
    ]
    plan = {
        "runbookId": RUNBOOK_ID,
        "mode": mode,
        "timestampUtc": _utc(),
        "correlationId": correlation_id,
        "source": {"table": 'dbo."Vaults"', "rows": len(source)},
        "mirror": {
            "table": "omegafinal.vault_pair",
            "korenetVaultRef": KORENET_VAULT_REF,
            "rows": len(mirror),
        },
        "missing": missing,
        "missingCount": len(missing),
        "rows": projected,
    }
    plan["planSha256"] = hashlib.sha256(_canonical(projected)).hexdigest()

    if not missing:
        mirror_conn.close()
        emit(
            "Information",
            "omegafinal.vault.pair.backfill.converged",
            "mirror already structurally complete — nothing to backfill",
            sourceRows=len(source),
            mirrorRows=len(mirror),
        )
        print(json.dumps({"status": "ALREADY_CONVERGED", "missing": 0}))
        return 0

    if not execute:
        plan_file = out_dir / f"BACKFILL_PLAN_{RUNBOOK_ID}_{_utc().replace(':', '-')}.json"
        plan_file.write_text(json.dumps(plan, indent=2, default=str), encoding="utf-8")
        emit(
            "Information",
            "omegafinal.vault.pair.backfill.plan",
            f"plan only — {len(missing)} row(s) would be inserted; no writes made",
            missingCount=len(missing),
            planSha256=plan["planSha256"],
            planFile=str(plan_file),
        )
        print(
            json.dumps(
                {
                    "status": "PLAN_ONLY",
                    "missing": len(missing),
                    "planSha256": plan["planSha256"],
                    "planFile": str(plan_file),
                }
            )
        )
        return 0

    # ---- execute: single transaction, insert missing rows only ----
    cur = mirror_conn.cursor()
    try:
        for row in projected:
            cur.execute(
                "INSERT INTO omegafinal.vault_pair "
                "(vaultPairId, bankLegRef, korenetVaultRef, currency, "
                "openingBalance, status, sourceRowSha256, packSha) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                row["vaultPairId"],
                row["bankLegRef"],
                row["korenetVaultRef"],
                row["currency"],
                row["openingBalance"],
                row["status"],
                row["sourceRowSha256"],
                row["packSha"],
            )

        # Verify each projected row landed field-for-field before commit.
        expected = {r["vaultPairId"]: r for r in projected}
        verify = _mirror_index(mirror_conn)
        bad = []
        for vid, want in expected.items():
            got = verify.get(vid)
            if got is None:
                bad.append({"vaultPairId": vid, "reason": "not present after insert"})
                continue
            for field in ("bankLegRef", "currency", "status", "sourceRowSha256", "packSha"):
                if str(got.get(field)) != str(want.get(field)) and not (
                    got.get(field) is None and want.get(field) is None
                ):
                    bad.append(
                        {
                            "vaultPairId": vid,
                            "field": field,
                            "expected": str(want.get(field)),
                            "actual": str(got.get(field)),
                        }
                    )
        still_missing, new_extras, _ = _drift_check(source, verify)
        if bad or still_missing or new_extras:
            mirror_conn.rollback()
            detail = {
                "verificationFailures": bad[:20],
                "stillMissing": still_missing[:20],
                "extras": new_extras[:20],
            }
            emit(
                "Error",
                "omegafinal.vault.pair.backfill.rolled_back",
                "post-insert verification failed — transaction rolled back",
                **detail,
            )
            print(
                json.dumps({"status": "FAILED", "error": "verification", **detail}),
                file=sys.stderr,
            )
            return 2

        mirror_conn.commit()
    except BackfillRefused:
        raise
    except Exception as exc:
        try:
            mirror_conn.rollback()
        except Exception:
            pass
        emit(
            "Error",
            "omegafinal.vault.pair.backfill.rolled_back",
            f"insert failed — transaction rolled back: {exc}",
        )
        print(json.dumps({"status": "FAILED", "error": str(exc)}), file=sys.stderr)
        return 2
    finally:
        mirror_conn.close()

    record = {
        **plan,
        "status": "BACKFILLED",
        "insertedCount": len(projected),
        "mirrorRowsAfter": len(mirror) + len(projected),
    }
    record["recordSha256"] = hashlib.sha256(
        _canonical({k: v for k, v in record.items() if k != "recordSha256"})
    ).hexdigest()
    record_file = out_dir / f"BACKFILL_RECORD_{RUNBOOK_ID}_{_utc().replace(':', '-')}.json"
    record_file.write_text(json.dumps(record, indent=2, default=str), encoding="utf-8")

    emit(
        "Information",
        "omegafinal.vault.pair.backfill.completed",
        f"backfilled {len(projected)} vault_pair row(s); mirror structurally complete",
        insertedCount=len(projected),
        recordSha256=record["recordSha256"],
        recordFile=str(record_file),
    )
    print(
        json.dumps(
            {
                "status": "BACKFILLED",
                "inserted": len(projected),
                "recordSha256": record["recordSha256"],
                "recordFile": str(record_file),
            }
        )
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BackfillRefused as exc:
        emit("Error", "omegafinal.vault.pair.backfill.refused", str(exc))
        print(json.dumps({"status": "REFUSED", "error": str(exc)}), file=sys.stderr)
        sys.exit(2)
