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
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

import psycopg2

RUNBOOK_ID = "RB-ALL-ACCOUNT-UNIFICATION-ORCHESTRATOR-001"
ACTION = "RUN_ALL_ACCOUNT_UNIFICATION_ORCHESTRATOR"
API_BASE_URL = "http://korenet-api.default.svc.cluster.local"
SIGNING_KEY_FILE = Path(
    "/mnt/runbook-executor-kv/KORENET_TENANT_PROVISIONING_SIGNING_KEY"
)


def fail(message: str) -> None:
    print(json.dumps({"status": "FAILED", "error": message}), file=sys.stderr)
    raise SystemExit(2)


def parse_connection_string(raw: str) -> dict[str, str]:
    values = {}
    for item in raw.split(";"):
        if "=" not in item:
            continue
        key, value = item.split("=", 1)
        values[key.strip().lower().replace(" ", "")] = value.strip()
    result = {
        "host": values.get("host") or values.get("server"),
        "port": values.get("port", "5432"),
        "dbname": values.get("database"),
        "user": values.get("username") or values.get("userid") or values.get("user"),
        "password": values.get("password"),
        "sslmode": "require",
    }
    parsed = {key: value for key, value in result.items() if value}
    if not all(parsed.get(key) for key in ("host", "dbname", "user")):
        fail("Npgsql connection string is missing host, database, or user")
    return parsed


def connect_postgres(raw: str):
    if raw.startswith(("postgres://", "postgresql://")) or ";" not in raw:
        return psycopg2.connect(raw)
    return psycopg2.connect(**parse_connection_string(raw))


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
    signature = hmac.new(
        signing_key, signing_input.encode("ascii"), hashlib.sha256
    ).digest()
    return f"{signing_input}.{b64url(signature)}"


def count_onboarded_accounts(connection_string: str) -> int:
    query = """
        SELECT count(*)
        FROM public.linked_bank_accounts
        WHERE linked_at IS NOT NULL
          AND nullif(trim(id), '') IS NOT NULL
          AND nullif(trim(vault_id), '') IS NOT NULL
          AND nullif(trim(kore_id), '') IS NOT NULL
          AND nullif(trim(account_number), '') IS NOT NULL
    """
    with connect_postgres(connection_string) as connection:
        connection.set_session(readonly=True, autocommit=True)
        with connection.cursor() as cursor:
            cursor.execute(query)
            return int(cursor.fetchone()[0])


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
    if (
        not isinstance(timeout_seconds, int)
        or isinstance(timeout_seconds, bool)
        or not 300 <= timeout_seconds <= 1800
    ):
        fail("timeoutSeconds must be an integer from 300 through 1800")
    if parameters.get("execute") is not True:
        print(json.dumps({"status": "DRY_RUN", "runbookId": RUNBOOK_ID}))
        return

    connection_string = os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip()
    if not connection_string:
        fail("KORENET_PG_CONNECTION_STRING is not configured")
    try:
        signing_key = (
            SIGNING_KEY_FILE.read_text(encoding="utf-8").strip().encode("utf-8")
        )
    except OSError:
        fail("KoreNet API signing key file is unavailable")
    if not signing_key:
        fail("KoreNet API signing key file is empty")

    onboarded_count = count_onboarded_accounts(connection_string)
    if onboarded_count < 1:
        fail("no onboarded linked accounts were found")
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    result = run_orchestrator(
        mint_service_token(signing_key), correlation_id, timeout_seconds
    )
    entities_processed = int(result.get("entitiesProcessed", 0))
    accounts_synced = int(result.get("accountsSynced", 0))
    failed_entities = int(result.get("failedEntities", -1))
    if result.get("success") is not True or failed_entities != 0:
        fail("global account unification reported failures")
    if entities_processed < 1 or accounts_synced < onboarded_count:
        fail("global account unification did not cover every onboarded linked account")

    print(
        json.dumps(
            {
                "status": "NOT_EVIDENCED",
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "onboardedAccounts": onboarded_count,
                "entitiesProcessed": entities_processed,
                "accountsSynced": accounts_synced,
                "failedEntities": failed_entities,
                "movesMoney": False,
                "mutatesBalances": False,
            },
            separators=(",", ":"),
        )
    )


if __name__ == "__main__":
    main()
