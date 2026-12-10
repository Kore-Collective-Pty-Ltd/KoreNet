#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
import base64
import hashlib
import hmac
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import uuid
from contextlib import closing
from pathlib import Path

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from _sql_env import connect as _sql_connect  # noqa: E402
from _sql_env import try_sql_connection_string as _sql_connstr_opt  # noqa: E402

RUNBOOK_ID = "RB-ALL-ACCOUNT-UNIFICATION-ORCHESTRATOR-001"
ACTION = "RUN_ALL_ACCOUNT_UNIFICATION_ORCHESTRATOR"
API_BASE_URL = "http://korenet-api.default.svc.cluster.local"
SIGNING_KEY_FILE = Path("/mnt/runbook-executor-kv/KORENET_TENANT_PROVISIONING_SIGNING_KEY")

# Azure SQL (PostgreSQL is retired). The catalogue is pinned so a connection
# string naming any other database cannot silently redirect the count.
SQL_ENV_VAR = "KORENET_SQL_CONNECTION_STRING"
DATABASE = "KoreNetProd"


def fail(message: str) -> None:
    print(json.dumps({"status": "FAILED", "error": message}), file=sys.stderr)
    raise SystemExit(2)


def resolve_connection_string() -> str:
    """Resolve the Azure SQL connection string, fail closed. Never printed."""
    raw = _sql_connstr_opt(SQL_ENV_VAR)
    if not raw:
        fail(f"{SQL_ENV_VAR} is not configured")
    if re.match(r"(?i)^\s*postgres(ql)?://", raw):
        fail("connection string is not an Azure SQL connection string; PostgreSQL is retired")
    return raw


def connect_sql(raw: str):
    """Open an Azure SQL connection (autocommit off; the read is rolled back)."""
    return _sql_connect(raw, autocommit=False, timeout=30, database=DATABASE)


def b64url(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def mint_service_token(signing_key: bytes) -> str:
    issued = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    claims = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "sub": "mcp-runbook-executor",
        "email": "mcp-runbook-executor@korenet.cloud",
        "role": "orchestration_operator",
        "roles": ["orchestration_operator"],
        "iat": issued,
        "nbf": issued,
        "exp": issued + 300,
        "jti": uuid.uuid4().hex,
    }
    signing_input = ".".join(
        (
            b64url(json.dumps(header, separators=(",", ":"), sort_keys=True).encode()),
            b64url(json.dumps(claims, separators=(",", ":"), sort_keys=True).encode()),
        )
    )
    signature = hmac.new(signing_key, signing_input.encode("ascii"), hashlib.sha256).digest()
    return f"{signing_input}.{b64url(signature)}"


def count_onboarded_accounts(connection_string: str) -> int:
    query = """
        SELECT COUNT(*)
        FROM fabric.linked_bank_accounts
        WHERE linked_at IS NOT NULL
          AND NULLIF(TRIM(id), N'') IS NOT NULL
          AND NULLIF(TRIM(vault_id), N'') IS NOT NULL
          AND NULLIF(TRIM(kore_id), N'') IS NOT NULL
          AND NULLIF(TRIM(account_number), N'') IS NOT NULL
    """
    # SQL Server has no session read-only mode: the count runs inside a
    # transaction that is always rolled back, so nothing can persist.
    with closing(connect_sql(connection_string)) as connection:
        try:
            with connection.cursor() as cursor:
                cursor.execute(query)
                return int(cursor.fetchone()[0])
        finally:
            connection.rollback()


def run_orchestrator(token: str, correlation_id: str, timeout_seconds: int) -> dict:
    body = json.dumps({"correlationId": correlation_id}).encode("utf-8")
    request = urllib.request.Request(
        f"{API_BASE_URL}/api/Unify/orchestrator/execute",
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "X-Correlation-ID": correlation_id,
            "X-Source": "mcp-runbook-executor",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        fail(f"Unify API returned HTTP {error.code}")
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
        fail(f"Unify API request failed: {type(error).__name__}")
    if not isinstance(payload, dict):
        fail("Unify API returned a non-object response")
    return payload


def main() -> None:
    parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    intent = parameters.get("executionIntentObject") or {}
    expected_intent = {
        "runbookId": RUNBOOK_ID,
        "requestedAction": ACTION,
        "verificationOnly": False,
    }
    if any(intent.get(key) != value for key, value in expected_intent.items()):
        fail("executionIntentObject mismatch")
    if parameters.get("apiBaseUrl", API_BASE_URL) != API_BASE_URL:
        fail("apiBaseUrl must equal the fixed in-cluster KoreNet API endpoint")
    timeout_seconds = parameters.get("timeoutSeconds")
    if not isinstance(timeout_seconds, int) or isinstance(timeout_seconds, bool) or not 300 <= timeout_seconds <= 1800:
        fail("timeoutSeconds must be an integer from 300 through 1800")
    if parameters.get("execute") is not True:
        print(json.dumps({"status": "DRY_RUN", "runbookId": RUNBOOK_ID}))
        return

    connection_string = resolve_connection_string()
    try:
        signing_key = SIGNING_KEY_FILE.read_text(encoding="utf-8").strip().encode("utf-8")
    except OSError:
        fail("KoreNet API signing key file is unavailable")
    if not signing_key:
        fail("KoreNet API signing key file is empty")

    onboarded_count = count_onboarded_accounts(connection_string)
    if onboarded_count < 1:
        fail("no onboarded linked accounts were found")
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    result = run_orchestrator(mint_service_token(signing_key), correlation_id, timeout_seconds)
    entities_processed = int(result.get("entitiesProcessed", 0))
    accounts_synced = int(result.get("accountsSynced", 0))
    failed_entities = int(result.get("failedEntities", -1))
    if result.get("success") is not True or failed_entities != 0:
        fail("global account unification reported failures")
    if entities_processed < 1 or accounts_synced < onboarded_count:
        fail("global account unification did not cover every onboarded linked account")

    print(json.dumps({
        "status": "NOT_EVIDENCED",
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "onboardedAccounts": onboarded_count,
        "entitiesProcessed": entities_processed,
        "accountsSynced": accounts_synced,
        "failedEntities": failed_entities,
        "movesMoney": False,
        "mutatesBalances": False,
    }, separators=(",", ":")))


if __name__ == "__main__":
    main()