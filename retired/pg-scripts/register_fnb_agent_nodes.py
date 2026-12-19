"""Register the FNB Agent.Node pair in railsync.bank_agent_node.

Registration records WHAT EXISTS and HOW IT IS BOUND. It asserts nothing about
reachability or readiness — `enabled` and `production_enabled` both start false,
and readiness is measured separately by the node itself and written to
railsync.bank_node_readiness.

The vault binding is granted with least privilege: REQUEST_POSTING and
REQUEST_SETTLEMENT are deliberately NOT granted. This node observes and
reconciles; money movement stays behind the gated runbook executor.

  python Scripts/register_fnb_agent_nodes.py --apply
"""

from __future__ import annotations

import argparse
import base64
import json
<<<<<<< origin/main
import re
import subprocess
import uuid

import psycopg2

DATABASE = "korenet_fabric"
=======
import pathlib as _sqle_plib
import subprocess
import sys as _sqle_sys
import uuid

for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
    if (_sqle_d / "Scripts" / "_sql_env.py").exists():
        _sqle_sys.path.insert(0, str(_sqle_d / "Scripts"))
        break
from _sql_env import connect as sql_connect  # noqa: E402
from _sql_env import to_pyodbc, try_sql_connection_string  # noqa: E402

# Azure SQL (KoreNetProd). PostgreSQL is retired: the connection string comes
# from the environment (KORENET_SQL_CONNECTION_STRING and the other names
# _sql_env honours) or, failing that, the default/korenet-secrets secret.
SQL_SECRET_CONTEXT = "akskoreneet"
SQL_SECRET_NAMESPACE = "default"
SQL_SECRET_NAME = "korenet-secrets"
SQL_SECRET_KEY = "sql-connection-string"

>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
TENANT_ID = "c44685be-fd01-4433-a3b6-c46d3e11b82c"
ENVIRONMENT = "production"
REGION = "southafricanorth"
CLUSTER = "aks-korenet-banks-southafricanorth"
NAMESPACE = "korenet"

KORENET_NODE_ID = f"korenet.bank-rail.fnb.{ENVIRONMENT}.{REGION}"
BANK_NODE_ID = f"bankface.fnb.{ENVIRONMENT}.{REGION}"

CAPABILITIES = [
    "OBSERVE_TRANSACTION",
    "RETRIEVE_STATEMENT",
    "RETRIEVE_BALANCE",
    "ACKNOWLEDGE_EVENT",
    "RECONCILE",
]
SCHEMA_VERSIONS = ["1.0.0"]

NODES = [
    {
        "node_id": KORENET_NODE_ID,
        "node_side": "KORENET",
        # No endpoint_host: this node is the KoreNet side; it has no bank host.
        "endpoint_host": None,
        # Key Vault object NAMES only — never values.
        "credential_reference": "FNB-CLIENT-ID",
        "certificate_reference": "FNB-TRANSPORT-CERT-PFX",
    },
    {
        "node_id": BANK_NODE_ID,
        "node_side": "BANK_FACING",
        # NULL, not a guess. FNB has not issued production coordinates for this
        # channel; inventing a plausible host is how an unverified URL becomes
        # treated as fact.
        "endpoint_host": None,
        "credential_reference": "FNB-CLIENT-ID",
        "certificate_reference": "FNB-TRANSPORT-CERT-PFX",
    },
]

VAULT_BINDING = {
    "vault_id": "FNB-ZAR-VAULT-TREASURY-627921",
    "currency": "ZAR",
    "ledger_reference": "korenet_fabric:CoreLedger",
    "shadow_reference": "korenet_fabric:railsync.bank_shadow_ledger",
    "settlement_context": "FNB-ZAR-SETTLEMENT",
    "permissions": ["READ_LEDGER", "READ_BALANCE", "RECONCILE", "PUBLISH_LEDGER_EVENT"],
    "reconciliation_policy": {
        "intervalSeconds": 900,
        "amountTolerance": "0",
        "timestampToleranceSeconds": 86400,
        "onMismatch": "record verdict and alert; never force to MATCHED",
    },
}


<<<<<<< origin/main
def connection_string() -> str:
=======
NODE_UPSERT_SQL = """
MERGE railsync.bank_agent_node WITH (HOLDLOCK) AS t
USING (
    SELECT
        CAST(? AS nvarchar(450)) AS node_id,
        CAST(? AS nvarchar(max)) AS node_side,
        CAST(? AS nvarchar(max)) AS [environment],
        CAST(? AS nvarchar(max)) AS [region],
        CAST(? AS uniqueidentifier) AS tenant_id,
        CAST(? AS nvarchar(max)) AS [cluster],
        CAST(? AS nvarchar(max)) AS [namespace],
        CAST(? AS nvarchar(max)) AS capabilities,
        CAST(? AS nvarchar(max)) AS schema_versions,
        CAST(? AS nvarchar(max)) AS endpoint_host,
        CAST(? AS nvarchar(max)) AS credential_reference,
        CAST(? AS nvarchar(max)) AS certificate_reference
) AS s
ON t.node_id = s.node_id
WHEN MATCHED THEN UPDATE SET
    capabilities = s.capabilities,
    schema_versions = s.schema_versions,
    [cluster] = s.[cluster],
    [namespace] = s.[namespace],
    credential_reference = s.credential_reference,
    certificate_reference = s.certificate_reference,
    [enabled] = 1
WHEN NOT MATCHED THEN INSERT (
    node_id, bank_id, bank_name, bank_swift, node_side, [environment],
    [region], tenant_id, [cluster], [namespace], protocol, api_version,
    capabilities, schema_versions, endpoint_host,
    credential_reference, certificate_reference,
    [enabled], production_enabled, registered_at
) VALUES (
    s.node_id, N'FNB', N'First National Bank (FirstRand Bank Limited)', N'FIRNZAJJ',
    s.node_side, s.[environment], s.[region], s.tenant_id, s.[cluster],
    s.[namespace], N'korenet.bank-rail', N'v1', s.capabilities,
    s.schema_versions, s.endpoint_host, s.credential_reference,
    s.certificate_reference,
    1, 0, SYSUTCDATETIME()
);
"""

VAULT_BINDING_UPSERT_SQL = """
MERGE railsync.bank_vault_binding WITH (HOLDLOCK) AS t
USING (
    SELECT
        CAST(? AS uniqueidentifier) AS binding_id,
        CAST(? AS nvarchar(max)) AS node_id,
        CAST(? AS nvarchar(max)) AS vault_id,
        CAST(? AS nvarchar(8)) AS currency,
        CAST(? AS nvarchar(max)) AS [environment],
        CAST(? AS nvarchar(max)) AS ledger_reference,
        CAST(? AS nvarchar(max)) AS shadow_reference,
        CAST(? AS nvarchar(max)) AS settlement_context,
        CAST(? AS nvarchar(max)) AS [permissions],
        CAST(? AS nvarchar(max)) AS reconciliation_policy
) AS s
ON t.node_id = s.node_id AND t.vault_id = s.vault_id AND t.currency = s.currency
WHEN MATCHED THEN UPDATE SET
    [permissions] = s.[permissions],
    reconciliation_policy = s.reconciliation_policy
WHEN NOT MATCHED THEN INSERT (
    binding_id, node_id, bank_id, vault_id, currency, [environment],
    ledger_reference, shadow_reference, settlement_context,
    [permissions], reconciliation_policy, granted_at
) VALUES (
    s.binding_id, s.node_id, N'FNB', s.vault_id, s.currency, s.[environment],
    s.ledger_reference, s.shadow_reference, s.settlement_context,
    s.[permissions], s.reconciliation_policy, SYSUTCDATETIME()
);
"""


def connection_string() -> str:
    """Resolve the Azure SQL connection string (pyodbc form), fail-closed.

    The value is never printed or logged.
    """
    from_env = try_sql_connection_string()
    if from_env:
        return to_pyodbc(from_env)
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    raw = subprocess.run(
        [
            "kubectl",
            "--context",
<<<<<<< origin/main
            "akskoreneet",
            "-n",
            "korenet-copilot",
            "get",
            "secret",
            "mcp-postgres-db",
            "-o",
            "jsonpath={.data.POSTGRES_CONNECTION_STRING}",
=======
            SQL_SECRET_CONTEXT,
            "-n",
            SQL_SECRET_NAMESPACE,
            "get",
            "secret",
            SQL_SECRET_NAME,
            "-o",
            f"jsonpath={{.data.{SQL_SECRET_KEY}}}",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
<<<<<<< origin/main
    conn = base64.b64decode(raw).decode()
    return re.sub(r"/([A-Za-z0-9_\-]+)(\?|$)", f"/{DATABASE}\\2", conn, count=1)
=======
    if not raw:
        raise RuntimeError(
            f"FAIL-CLOSED: {SQL_SECRET_NAMESPACE}/{SQL_SECRET_NAME} has no "
            f"{SQL_SECRET_KEY} key"
        )
    return to_pyodbc(base64.b64decode(raw).decode())


def _permissions(value):
    """Permissions are stored as a JSON array (nvarchar); surface them as a list."""
    if isinstance(value, str):
        try:
            return json.loads(value)
        except ValueError:
            return value
    return value
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    if not args.apply:
        print(
            json.dumps(
                {
                    "wouldRegister": [n["node_id"] for n in NODES],
                    "vaultBinding": VAULT_BINDING,
                },
                indent=2,
            )
        )
        return 0

<<<<<<< origin/main
    with psycopg2.connect(connection_string()) as conn, conn.cursor() as cur:
        for node in NODES:
            cur.execute(
                """
                INSERT INTO railsync.bank_agent_node (
                    node_id, bank_id, bank_name, bank_swift, node_side, environment,
                    region, tenant_id, cluster, namespace, protocol, api_version,
                    capabilities, schema_versions, endpoint_host,
                    credential_reference, certificate_reference,
                    enabled, production_enabled
                ) VALUES (
                    %s,'FNB','First National Bank (FirstRand Bank Limited)','FIRNZAJJ',
                    %s,%s,%s,%s,%s,%s,'korenet.bank-rail','v1',%s,%s,%s,%s,%s,
                    true, false
                )
                ON CONFLICT (node_id) DO UPDATE SET
                    capabilities = EXCLUDED.capabilities,
                    schema_versions = EXCLUDED.schema_versions,
                    cluster = EXCLUDED.cluster,
                    namespace = EXCLUDED.namespace,
                    credential_reference = EXCLUDED.credential_reference,
                    certificate_reference = EXCLUDED.certificate_reference,
                    enabled = EXCLUDED.enabled
                """,
=======
    with sql_connect(connection_string()) as conn, conn.cursor() as cur:
        for node in NODES:
            cur.execute(
                NODE_UPSERT_SQL,
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
                (
                    node["node_id"],
                    node["node_side"],
                    ENVIRONMENT,
                    REGION,
                    TENANT_ID,
                    CLUSTER,
                    NAMESPACE,
                    json.dumps(CAPABILITIES),
                    json.dumps(SCHEMA_VERSIONS),
                    node["endpoint_host"],
                    node["credential_reference"],
                    node["certificate_reference"],
                ),
            )

        cur.execute(
<<<<<<< origin/main
            """
            INSERT INTO railsync.bank_vault_binding (
                binding_id, node_id, bank_id, vault_id, currency, environment,
                ledger_reference, shadow_reference, settlement_context,
                permissions, reconciliation_policy
            ) VALUES (%s,%s,'FNB',%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (node_id, vault_id, currency) DO UPDATE SET
                permissions = EXCLUDED.permissions,
                reconciliation_policy = EXCLUDED.reconciliation_policy
            """,
=======
            VAULT_BINDING_UPSERT_SQL,
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
            (
                str(uuid.uuid4()),
                KORENET_NODE_ID,
                VAULT_BINDING["vault_id"],
                VAULT_BINDING["currency"],
                ENVIRONMENT,
                VAULT_BINDING["ledger_reference"],
                VAULT_BINDING["shadow_reference"],
                VAULT_BINDING["settlement_context"],
<<<<<<< origin/main
                VAULT_BINDING["permissions"],
=======
                # JSON array: railsync.bank_vault_binding.permissions is nvarchar
                # and the bank_vault_binding_permissions trigger requires '['.
                json.dumps(VAULT_BINDING["permissions"]),
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
                json.dumps(VAULT_BINDING["reconciliation_policy"]),
            ),
        )

<<<<<<< origin/main
    with psycopg2.connect(connection_string()) as conn, conn.cursor() as cur:
        cur.execute("SET TRANSACTION READ ONLY")
        cur.execute(
            "SELECT node_id, node_side, enabled, production_enabled, endpoint_host "
            "FROM railsync.bank_agent_node WHERE bank_id='FNB' ORDER BY node_side"
=======
    # Read-back. SQL Server has no SET TRANSACTION READ ONLY; the session only
    # issues SELECTs and is always rolled back, so nothing it does can persist.
    conn = sql_connect(connection_string())
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT node_id, node_side, [enabled], production_enabled, endpoint_host "
            "FROM railsync.bank_agent_node WHERE bank_id = N'FNB' ORDER BY node_side"
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        )
        nodes = [
            dict(
                zip(
                    ("nodeId", "side", "enabled", "productionEnabled", "endpointHost"),
                    r,
                )
            )
            for r in cur.fetchall()
        ]
        cur.execute(
<<<<<<< origin/main
            "SELECT node_id, vault_id, currency, permissions "
            "FROM railsync.bank_vault_binding WHERE bank_id='FNB'"
        )
        bindings = [
            dict(zip(("nodeId", "vaultId", "currency", "permissions"), r))
            for r in cur.fetchall()
        ]
=======
            "SELECT node_id, vault_id, currency, [permissions] "
            "FROM railsync.bank_vault_binding WHERE bank_id = N'FNB'"
        )
        bindings = [
            {
                "nodeId": r[0],
                "vaultId": r[1],
                "currency": r[2],
                "permissions": _permissions(r[3]),
            }
            for r in cur.fetchall()
        ]
    finally:
        conn.rollback()
        conn.close()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

    print(
        json.dumps({"nodes": nodes, "vaultBindings": bindings}, indent=2, default=str)
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
