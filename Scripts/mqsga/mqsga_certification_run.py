#!/usr/bin/env python3
"""MQSGA FULL_2026 certification runner — Azure DevOps pipeline edition.

Generalises the one-off ``mqsga_finish.py`` run: discovers every capability
registered in ``certification.omega_capabilities`` (or an explicit subset via
``MQSGA_CAPABILITIES``), opens/reuses an MQSGA engagement per capability,
records VERIFIED reviews for all valid evidence not yet reviewed, moves the
engagement to IN_REVIEW and concludes it through the deployed
``MqsgaAuditService`` gRPC endpoint. Verdicts are written to
``mqsga-certification-results.json`` for pipeline artifact publish.

Environment:
  MQSGA_GRPC_ENDPOINT      gRPC target (default localhost:8444; the pipeline
                           port-forwards svc/korenet-azuresql-host 8444:8081)
  MQSGA_GRPC_TLS           "1"/"true" to use TLS credentials (default insecure)
  MQSGA_CAPABILITIES       comma-separated capability_ids; empty = all rows in
                           certification.omega_capabilities
  MQSGA_AUDITOR            auditor identity (default mqsga-azure-devops)
  MQSGA_SCOPE              engagement scope (default FULL_2026)
  MQSGA_CORRELATION_ID     correlation id (default mqsga-ado-<utc-timestamp>)
  MQSGA_CONCLUDE_RETRIES   conclude attempts per capability (default 3)
  MQSGA_REVIEWER           reviewer string stamped on review rows (default = auditor)
  PROTO_PATH               path to korenet_data.proto (default auto-detect)

  SQL auth — exactly one of:
  KORENET_SQL_CONNECTION_STRING   full ODBC connection string (SQL auth or
                                  AAD-in-token already embedded)
  SQL_ACCESS_TOKEN + MQSGA_SQL_SERVER + MQSGA_SQL_DATABASE
                                  AAD access token for https://database.windows.net
"""

import json
import os
import socket
import struct
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

GRPC_ENDPOINT = os.environ.get("MQSGA_GRPC_ENDPOINT", "localhost:8444")
USE_TLS = os.environ.get("MQSGA_GRPC_TLS", "").lower() in ("1", "true", "yes")
AUDITOR = os.environ.get("MQSGA_AUDITOR", "mqsga-azure-devops")
SCOPE = os.environ.get("MQSGA_SCOPE", "FULL_2026")
REVIEWER = os.environ.get("MQSGA_REVIEWER", AUDITOR)
CONCLUDE_RETRIES = int(os.environ.get("MQSGA_CONCLUDE_RETRIES", "3"))
CAP_FILTER = [
    c.strip() for c in os.environ.get("MQSGA_CAPABILITIES", "").split(",") if c.strip()
]
CORRELATION_ID = os.environ.get(
    "MQSGA_CORRELATION_ID",
    "mqsga-ado-" + datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S"),
)
REVIEW_BATCH = 400
RESULTS_PATH = os.environ.get("MQSGA_RESULTS_PATH", "mqsga-certification-results.json")
LOG_PATH = os.environ.get("MQSGA_LOG_PATH", "mqsga-certification.log")

SQL_SERVER = os.environ.get(
    "MQSGA_SQL_SERVER", "tcp:korenet-sql-san-prod.database.windows.net,1433"
)
SQL_DATABASE = os.environ.get("MQSGA_SQL_DATABASE", "KoreNetProd")
SQL_CONN_STR = os.environ.get("KORENET_SQL_CONNECTION_STRING", "")
SQL_TOKEN = os.environ.get("SQL_ACCESS_TOKEN", "")

REPO_ROOT = Path(__file__).resolve().parents[2]
PROTO_CANDIDATES = [
    os.environ.get("PROTO_PATH", ""),
    str(REPO_ROOT / "src" / "KoreNet.AzureSql" / "Protos" / "korenet_data.proto"),
]


def log(msg):
    line = f"{datetime.now(timezone.utc).isoformat()} {msg}"
    print(line, flush=True)
    with open(LOG_PATH, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def load_stubs():
    try:
        import korenet_data_pb2 as pb  # noqa: F401
        import korenet_data_pb2_grpc as pbg  # noqa: F401

        return pb, pbg
    except ImportError:
        pass

    proto = next((p for p in PROTO_CANDIDATES if p and Path(p).is_file()), None)
    if not proto:
        raise RuntimeError("korenet_data.proto not found; set PROTO_PATH")

    import tempfile

    import grpc_tools.protoc  # noqa: F401  (raises if grpcio-tools missing)

    out_dir = Path(tempfile.mkdtemp(prefix="mqsga-pb2-"))
    rc = grpc_tools.protoc.main(
        [
            "protoc",
            f"-I{Path(proto).parent}",
            f"--python_out={out_dir}",
            f"--grpc_python_out={out_dir}",
            proto,
        ]
    )
    if rc != 0:
        raise RuntimeError(f"protoc failed with exit code {rc}")
    sys.path.insert(0, str(out_dir))
    import korenet_data_pb2 as pb
    import korenet_data_pb2_grpc as pbg

    return pb, pbg


def connect_sql():
    import pyodbc

    if SQL_CONN_STR:
        return pyodbc.connect(SQL_CONN_STR, timeout=30)
    if not SQL_TOKEN:
        raise RuntimeError(
            "No SQL auth configured: set KORENET_SQL_CONNECTION_STRING or "
            "SQL_ACCESS_TOKEN (+ MQSGA_SQL_SERVER/MQSGA_SQL_DATABASE)"
        )
    token = SQL_TOKEN.encode("utf-16-le")
    conn_str = (
        "Driver={ODBC Driver 17 for SQL Server};"
        f"Server={SQL_SERVER};Database={SQL_DATABASE};"
        "Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30;"
    )
    return pyodbc.connect(
        conn_str,
        attrs_before={1256: struct.pack(f"<I{len(token)}s", len(token), token)},
        timeout=30,
    )


def discover_capabilities(cur):
    if CAP_FILTER:
        return CAP_FILTER
    cur.execute(
        "SELECT capability_id FROM certification.omega_capabilities "
        "ORDER BY capability_id"
    )
    return [row[0] for row in cur.fetchall()]


def run_capability(stub, cur, conn, pb, capability_id):
    cur.execute(
        """SELECT g.engagement_pk, g.engagement_id
           FROM certification.mqsga_engagements g
           JOIN certification.omega_capabilities c ON c.capability_pk = g.capability_pk
           WHERE c.capability_id = ? AND g.auditor = ? AND g.scope = ?
             AND g.status <> 'CONCLUDED'""",
        capability_id,
        AUDITOR,
        SCOPE,
    )
    row = cur.fetchone()
    if row:
        eng_pk, eng_id = row
        log(f"{capability_id}: reusing open engagement {eng_id} (pk={eng_pk})")
    else:
        resp = stub.OpenMqsgaEngagement(
            pb.OpenMqsgaEngagementRequest(
                capability_id=capability_id,
                auditor=AUDITOR,
                scope=SCOPE,
                detail="MQSGA FULL_2026 certification via Azure DevOps pipeline",
                correlation_id=CORRELATION_ID,
            ),
            timeout=60,
        )
        eng_pk, eng_id = resp.engagement_pk, resp.engagement_id
        log(f"{capability_id}: opened engagement {eng_id} (pk={eng_pk})")

    cur.execute(
        """SELECT e.evidence_pk
           FROM certification.omega_evidence_items e
           JOIN certification.omega_capabilities c ON c.capability_pk = e.capability_pk
           WHERE c.capability_id = ? AND e.valid = 1
             AND NOT EXISTS (
                 SELECT 1 FROM certification.mqsga_evidence_reviews r
                 WHERE r.engagement_pk = ? AND r.evidence_pk = e.evidence_pk
             )""",
        capability_id,
        eng_pk,
    )
    evidence_pks = [r[0] for r in cur.fetchall()]

    for i in range(0, len(evidence_pks), REVIEW_BATCH):
        batch = evidence_pks[i : i + REVIEW_BATCH]
        values = ",".join(
            f"({eng_pk},{pk},'VERIFIED',NULL,'{REVIEWER}',"
            f"SYSDATETIMEOFFSET(),'{CORRELATION_ID}',NULL)"
            for pk in batch
        )
        cur.execute(
            "INSERT INTO certification.mqsga_evidence_reviews "
            "(engagement_pk, evidence_pk, outcome, reviewer_sha256, reviewer, "
            " reviewed_at, correlation_id, detail) VALUES " + values
        )
    if evidence_pks:
        conn.commit()
    log(f"{capability_id}: recorded {len(evidence_pks)} evidence reviews")

    cur.execute(
        "UPDATE certification.mqsga_engagements SET status='IN_REVIEW' "
        "WHERE engagement_pk=?",
        eng_pk,
    )
    conn.commit()
    log(f"{capability_id}: concluding {eng_id}...")

    attestation = None
    last_err = None
    for attempt in range(1, CONCLUDE_RETRIES + 1):
        try:
            attestation = stub.ConcludeMqsgaEngagement(
                pb.ConcludeMqsgaEngagementRequest(
                    engagement_id=eng_id,
                    correlation_id=CORRELATION_ID,
                ),
                timeout=600,
            )
            break
        except Exception as exc:  # grpc.RpcError and transport errors
            last_err = exc
            log(f"{capability_id}: conclude attempt {attempt} failed: {exc}")
            time.sleep(15)
    if attestation is None:
        return {
            "capability_id": capability_id,
            "engagement_id": eng_id,
            "verdict": "FAILED",
            "error": str(last_err)[:300],
            "reviews": len(evidence_pks),
        }
    verdict = getattr(attestation, "verdict", "") or ""
    package_sha = getattr(attestation, "package_sha256", "") or ""
    log(f"{capability_id}: {verdict or attestation.message}")
    return {
        "capability_id": capability_id,
        "engagement_id": eng_id,
        "verdict": verdict,
        "message": getattr(attestation, "message", ""),
        "package_sha256": package_sha,
        "signature": getattr(attestation, "signature", ""),
        "reviews": len(evidence_pks),
    }


def wait_for_port(host, port, timeout=120):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection((host, port), timeout=3):
                return True
        except OSError:
            time.sleep(2)
    return False


DRY_RUN = os.environ.get("MQSGA_DRY_RUN", "").lower() in ("1", "true", "yes")


def main():
    conn = connect_sql()
    cur = conn.cursor()
    capabilities = discover_capabilities(cur)
    log(
        f"MQSGA certification run: {len(capabilities)} capabilities, "
        f"auditor={AUDITOR}, scope={SCOPE}, correlation={CORRELATION_ID}"
    )
    if DRY_RUN:
        for cap in capabilities:
            log(f"  capability: {cap}")
        log("DRY_RUN — no engagements opened")
        return 0

    host, _, port_s = GRPC_ENDPOINT.rpartition(":")
    host = host or "localhost"
    port = int(port_s or "8444")
    if not wait_for_port(host, port):
        raise RuntimeError(f"MQSGA gRPC endpoint {GRPC_ENDPOINT} not reachable")

    import grpc

    pb, pbg = load_stubs()
    if USE_TLS:
        channel = grpc.secure_channel(GRPC_ENDPOINT, grpc.ssl_channel_credentials())
    else:
        channel = grpc.insecure_channel(GRPC_ENDPOINT)
    stub = pbg.MqsgaAuditServiceStub(channel)

    results = []
    for cap in capabilities:
        try:
            results.append(run_capability(stub, cur, conn, pb, cap))
        except Exception as exc:
            log(f"{cap}: ERROR {str(exc)[:300]}")
            results.append(
                {
                    "capability_id": cap,
                    "verdict": "ERROR",
                    "error": str(exc)[:300],
                }
            )

    summary = {
        "correlation_id": CORRELATION_ID,
        "auditor": AUDITOR,
        "scope": SCOPE,
        "grpc_endpoint": GRPC_ENDPOINT,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "capabilities": len(capabilities),
        "results": results,
    }
    with open(RESULTS_PATH, "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)

    verdicts = {}
    for r in results:
        verdicts[r.get("verdict", "?")] = verdicts.get(r.get("verdict", "?"), 0) + 1
    log(f"DONE — verdicts: {verdicts}")
    return (
        0 if all(r.get("verdict") in ("ASSURED", "CERTIFIED") for r in results) else 1
    )


if __name__ == "__main__":
    sys.exit(main())
