"""Scoped, opt-in ESSL / ALIE / RCE simulation-review worker.

The SQL inbox is the durable authority for submission, decisions, claims,
fenced leases and neutral results. SQL binds the authenticated database
principal; this module does not grant identities or alter K-ALEF permissions.
"""

from __future__ import annotations

import json
import os
import re
import struct
from contextlib import closing
from typing import Any

from essl_artifacts import _json, build_manifest
from essl_evaluation import (
    ENGINES,
    MAX_BYTES,
    EvaluationError,
    Scope,
    _digest,
    _unique_keys,
    evaluate,
)
from essl_local_bridge import record_neutral_review


def connect_workload_identity():
    """One connection per operation, no shared connection or credential fallback."""
    import pyodbc
    from azure.identity import WorkloadIdentityCredential

    server = os.environ["KALEF_SQL_SERVER"]
    database = os.environ["KALEF_SQL_DATABASE"]
    if not re.fullmatch(r"[a-zA-Z0-9.-]+", server) or not re.fullmatch(
        r"[a-zA-Z0-9_-]+", database
    ):
        raise ValueError("invalid SQL resource binding")
    if os.getenv("KALEF_MSSQL_CONNECTION_STRING"):
        raise ValueError("simulation inbox requires explicit workload identity")
    with WorkloadIdentityCredential() as credential:
        token = credential.get_token("https://database.windows.net/.default").token
    raw = token.encode("utf-16-le")
    return pyodbc.connect(
        "Driver={ODBC Driver 18 for SQL Server};"
        f"Server=tcp:{server},1433;Database={database};"
        "Encrypt=yes;TrustServerCertificate=no;Connection Timeout=15;",
        attrs_before={1256: struct.pack(f"<I{len(raw)}s", len(raw), raw)},
        autocommit=True,
        timeout=15,
    )


class SqlInbox:
    """Only fixed stored procedures; each call uses the authenticated SQL identity."""

    def __init__(self, scope: Scope, connect=connect_workload_identity):
        self.scope = scope
        self._connect = connect

    def _call(self, operation: str, *args):
        procedures = {
            "enqueue": "EXEC kalef.essl_enqueue ?,?,?,?,?,?",
            "review": "EXEC kalef.essl_review ?,?,?,?,?,?",
            "claim": "EXEC kalef.essl_claim ?,?,?",
            "finish": "EXEC kalef.essl_finish ?,?,?,?,?,?,?",
            "status": "EXEC kalef.essl_status ?,?,?,?,?",
        }
        with closing(self._connect()) as conn, closing(conn.cursor()) as cur:
            cur.execute(
                procedures[operation],
                self.scope.profile,
                self.scope.tenant_id,
                self.scope.compartment_id,
                *args,
            )
            # NOCOUNT procedures return one result set after commit.
            if cur.description is None:
                raise RuntimeError("SQL inbox response missing")
            columns = [column[0] for column in cur.description]
            row = cur.fetchone()
            return dict(zip(columns, row)) if row is not None else None

    def enqueue(self, engine: str, bundle: dict[str, Any]):
        # These are exact transport bindings, not authentication by body.
        if engine not in ENGINES or bundle.get("engine") != engine:
            raise EvaluationError("producer engine binding mismatch")
        raw = _json(bundle)
        if len(raw.encode("utf-8")) > MAX_BYTES:
            raise EvaluationError("artifact exceeds transport bound")
        receipt = evaluate(build_manifest(bundle, self.scope), self.scope)
        return self._call("enqueue", engine, receipt["receiptDigest"], raw)

    def review(self, engine, digest, approve):
        if engine not in ENGINES or type(approve) is not bool:
            raise EvaluationError("invalid review binding")
        return self._call("review", engine, _digest(digest, "digest"), approve)

    def claim(self):
        return self._call("claim")

    def finish(self, job, *, result=None, failure=None):
        return self._call(
            "finish",
            job["digest"],
            job["leaseToken"],
            _json(result) if result is not None else None,
            failure,
        )

    def status(self, engine, digest):
        if engine not in ENGINES:
            raise EvaluationError("invalid engine binding")
        return self._call("status", engine, _digest(digest, "digest"))


def evaluate_claim(job, scope: Scope):
    """Recompute the source evidence inside the worker, never trust a receipt."""
    raw = job["bundle"]
    if not isinstance(raw, str) or len(raw.encode("utf-8")) > MAX_BYTES:
        raise EvaluationError("artifact exceeds worker bound")
    bundle = json.loads(raw, object_pairs_hook=_unique_keys)
    if not isinstance(bundle, dict) or bundle.get("engine") != job["engine"]:
        raise EvaluationError("claimed engine binding mismatch")
    receipt = evaluate(build_manifest(bundle, scope), scope)
    if receipt["receiptDigest"] != job["digest"]:
        raise EvaluationError("claimed digest does not match recomputed evidence")
    reviewer = job["reviewerRef"]
    if not isinstance(reviewer, str) or not re.fullmatch(r"sql:[a-f0-9]{64}", reviewer):
        raise EvaluationError("authenticated reviewer reference missing")
    return receipt, reviewer


def process_one(inbox):
    """At-most-one durable completion, even if pure evaluation is retried.

    Completion is fenced by a database-issued lease. An indeterminate SQL
    result is deliberately not re-submitted here; the next claim/reconciliation
    observes the original digest and any expired lease.
    """
    job = inbox.claim()
    if job is None:
        return {"status": "IDLE"}
    try:
        receipt, reviewer = evaluate_claim(job, inbox.scope)
    except (ValueError, KeyError, TypeError, RecursionError, ArithmeticError):
        result = inbox.finish(job, failure="INVALID_ARTIFACT")
    else:
        try:
            neutral = record_neutral_review({"receipt": receipt, "reviewer": reviewer})
            if (
                neutral.get("receiptDigest") != job["digest"]
                or neutral.get("sentiment") != "REQUIRES_REVIEW"
                or neutral.get("outcomeCount") != 0
                or neutral.get("verifiedPositive") != 0
                or neutral.get("productionPromotionAllowed") is not False
                or neutral.get("externalSubmissionAllowed") is not False
            ):
                raise ValueError("non-neutral bridge response")
            result_payload = {
                "schema": "kalef/essl-worker-result/v1",
                "status": "DURABLE_SIMULATION_REVIEW",
                "classification": "SIMULATED",
                "scope": inbox.scope.as_dict(),
                "engine": job["engine"],
                "receiptDigest": job["digest"],
                "evaluation": receipt,
                "canonicalPreview": neutral,
                "productionPromotionAllowed": False,
                "externalSubmissionAllowed": False,
                "independentlyVerified": False,
            }
        except Exception:
            result = inbox.finish(job, failure="RETRYABLE")
        else:
            result = inbox.finish(job, result=result_payload)
    if (
        not result
        or result.get("digest") != job["digest"]
        or result.get("state") not in ("RECORDED", "READY", "DEAD_LETTER")
    ):
        raise RuntimeError("durable completion not observed")
    return {"status": result["state"], "receiptDigest": job["digest"]}


def configured_inbox():
    enabled = os.getenv("KALEF_ESSL_WORKER_ENABLED", "0")
    if enabled == "0":
        return None
    if enabled != "1" or os.getenv("KALEF_REQUIRE_MSSQL") != "1":
        raise RuntimeError("simulation worker requires explicit durable SQL mode")
    scope = Scope(
        os.environ["KALEF_ESSL_PROFILE"],
        os.environ["KALEF_ESSL_TENANT"],
        os.environ["KALEF_ESSL_COMPARTMENT"],
    )
    return SqlInbox(scope)
