"""Bounded internal read API for the OmegaFinal product-fabric mirror.

Serves POST /internal/omegafinal/read — the endpoint the Stage-A daily
verdict CronJob and the vault demote runbook call. This is NOT an
arbitrary-SQL surface: only named queries from a fixed allowlist run, each
a SELECT-only statement with bound parameters. Every call is tagged with
correlationId + agentId for the audit trail.

Fail-closed: no SQL connection string -> success=false, never a fake read.
Callers must present ``Authorization: Bearer <OMEGAFINAL_READ_TOKEN>``; when
the token is not configured on the server every call is refused (503).
"""

from __future__ import annotations

import hmac
import logging
import os
import re
from typing import Any, Dict, Optional

import pyodbc
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

from korenet_infrastructure.persistence.sync_ledger_schema import (
    resolve_sql_connection_string,
)

logger = logging.getLogger("KoreNet.OmegaFinalRead")

router = APIRouter(tags=["OmegaFinal Internal Read"])

# Named-query allowlist. Each entry: (SELECT-only SQL, [param names]).
# vault_pair_index is the mirror index the Stage-A verdict + demote runbook
# read; keyed on omegafinal.vault_pair.korenetVaultRef.
_QUERIES: Dict[str, tuple] = {
    "vault_pair_index": (
        "SELECT vaultPairId, bankLegRef, korenetVaultRef, currency, "
        "openingBalance, status, sourceRowSha256, packSha "
        "FROM omegafinal.vault_pair WHERE korenetVaultRef = ?",
        ["korenetVaultRef"],
    ),
}


class ReadRequest(BaseModel):
    query: str = Field(min_length=1, max_length=128)
    parameters: Dict[str, Any] = Field(default_factory=dict)
    correlationId: Optional[str] = None
    agentId: Optional[str] = None


def _candidate_dsns() -> list:
    """Ordered (label, dsn) candidates for the OmegaFinal mirror store.

    Since the Stage-A consolidation, omegafinal.vault_pair lives in
    KoreNetProd — the SAME database as the canonical fabric DSN. The
    OMEGAFINAL_SQL_SERVER / OMEGAFINAL_SQL_DATABASE overrides therefore
    exist only for pre-consolidation compatibility: they are redundant in
    the correct configuration and dangerous when stale (the Dec 3/6
    read_failed outages were caused entirely by stale override values
    re-applied from out-of-repo manifests). Candidates:

    1. OMEGAFINAL_SQL_CONNECTION_STRING — full dedicated DSN (verbatim,
       sole candidate when set).
    2. Canonical DSN rewritten to the override target, when the overrides
       are set AND differ from the canonical target.
    3. Canonical DSN verbatim — the consolidated-truth fallback. When the
       override target is stale or unreachable the read still succeeds
       here, and the response annotates which target served.
    """
    dedicated = os.getenv("OMEGAFINAL_SQL_CONNECTION_STRING")
    if dedicated:
        return [("dedicated", dedicated)]
    base = resolve_sql_connection_string()
    if not base:
        return []
    candidates = []
    server = os.getenv("OMEGAFINAL_SQL_SERVER")
    database = os.getenv("OMEGAFINAL_SQL_DATABASE")
    if server or database:
        out = base
        if server:
            out = re.sub(
                r"(?i)(server\s*=\s*(?:tcp:)?)[^;,]+(,\d+)?",
                lambda m: m.group(1) + server + (m.group(2) or ""),
                out,
                count=1,
            )
        if database:
            if re.search(r"(?i)database\s*=", out):
                out = re.sub(
                    r"(?i)database\s*=\s*[^;]+", "Database=" + database, out, count=1
                )
            else:
                out = out.rstrip(";") + ";Database=" + database
        if out != base:
            candidates.append(("override", out))
    candidates.append(("canonical", base))
    return candidates


def _omegafinal_dsn() -> Optional[str]:
    candidates = _candidate_dsns()
    return candidates[0][1] if candidates else None


def _connect(dsn: str, timeout: int):
    """Open the mirror connection.

    pyodbc_connect() deliberately strips User Id/Password/Authentication
    whenever AZURE_FEDERATED_TOKEN_FILE is present — correct for the fabric
    DB (the pod's workload identity is provisioned there) but wrong for
    KoreNetLedgerDb, where the service principal is the granted principal
    and the pod identity has no login. The mirror read therefore connects
    with the SP credential explicitly, in ODBC DSN form.
    """
    # Token-path repair (read_failed remediation 2026-12-05): when the DSN
    # carries no embedded SP credential, the only auth this driver build
    # supports in-pod is the workload-identity token attached via
    # attrs_before — "Active Directory Default" (either spelling) is
    # rejected outright by the driver. Delegate to pyodbc_connect(), which
    # strips the Authentication keyword and attaches the federated token.
    # Verified: the pod identity reads omegafinal.vault_pair on KoreNetProd.
    if not re.search(r"(?i)\b(user id|uid|password|pwd)\s*=", dsn):
        from korenet_infrastructure.persistence.sync_ledger_schema import pyodbc_connect

        conn = pyodbc_connect(dsn, timeout=max(1, timeout))
    else:
        connstr = dsn
        if "Driver=" not in connstr:
            connstr = "Driver={ODBC Driver 18 for SQL Server};" + connstr
        connstr = re.sub(r"(?i)\bUser Id\s*=", "UID=", connstr)
        connstr = re.sub(r"(?i)\bPassword\s*=", "PWD=", connstr)
        connstr = re.sub(
            r"(?i)Authentication\s*=\s*Active Directory Service Principal",
            "Authentication=ActiveDirectoryServicePrincipal",
            connstr,
        )
        conn = pyodbc.connect(connstr, timeout=max(1, timeout), autocommit=False)
    try:
        conn.timeout = max(1, int(os.getenv("KORENET_SQL_QUERY_TIMEOUT", "60")))
    except (TypeError, ValueError):
        conn.timeout = 60
    return conn


def _rows(cur) -> list:
    cols = [c[0] for c in (cur.description or [])]
    return [dict(zip(cols, row)) for row in cur.fetchall()]


def _require_read_token(authorization: Optional[str]) -> None:
    expected = os.getenv("OMEGAFINAL_READ_TOKEN", "")
    if not expected:
        logger.error("omegafinal read refused: OMEGAFINAL_READ_TOKEN not configured")
        raise HTTPException(status_code=503, detail="read_token_unconfigured")
    scheme, _, presented = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not hmac.compare_digest(
        presented.strip().encode("utf-8"), expected.encode("utf-8")
    ):
        raise HTTPException(status_code=401, detail="unauthorized")


@router.post("/internal/omegafinal/read")
def omegafinal_read(
    request: ReadRequest,
    authorization: Optional[str] = Header(default=None),
):
    _require_read_token(authorization)
    spec = _QUERIES.get(request.query)
    if spec is None:
        return {
            "success": False,
            "error": f"unknown_query:{request.query}",
            "correlationId": request.correlationId,
        }
    sql, param_names = spec
    params = [request.parameters.get(n) for n in param_names]
    if any(v is None for v in params):
        return {
            "success": False,
            "error": f"missing_parameters:{','.join(param_names)}",
            "correlationId": request.correlationId,
        }

    candidates = _candidate_dsns()
    if not candidates:
        logger.error(
            "omegafinal read refused: no SQL connection configured "
            "(agent=%s correlation=%s)",
            request.agentId,
            request.correlationId,
        )
        return {
            "success": False,
            "error": "sql_connection_unavailable",
            "correlationId": request.correlationId,
        }

    result_sets = None
    served_by = None
    last_exc = None
    for label, conn_str in candidates:
        try:
            db = _connect(
                conn_str, timeout=int(os.getenv("OMEGAFINAL_READ_TIMEOUT", "30"))
            )
            try:
                cur = db.cursor()
                cur.execute(sql, params)
                result_sets = _rows(cur)
            finally:
                db.close()
            served_by = label
            break
        except Exception as exc:  # noqa: BLE001 — error paths must not leak internals
            last_exc = exc
            logger.error(
                "omegafinal read target=%s failed query=%s agent=%s correlation=%s: %s",
                label,
                request.query,
                request.agentId,
                request.correlationId,
                exc,
            )
    if result_sets is None:
        logger.error(
            "omegafinal read failed all targets query=%s agent=%s correlation=%s: %s",
            request.query,
            request.agentId,
            request.correlationId,
            last_exc,
        )
        return {
            "success": False,
            "error": "read_failed",
            "correlationId": request.correlationId,
        }

    logger.info(
        "omegafinal read query=%s rows=%d agent=%s correlation=%s",
        request.query,
        len(result_sets),
        request.agentId,
        request.correlationId,
    )
    return {
        "success": True,
        "resultSets": result_sets,
        "mirrorTarget": served_by,
        "correlationId": request.correlationId,
    }
