"""Register the FNB Agent.Node pair in railsync.bank_agent_node.

Registration records what exists and how it is bound. It asserts nothing about
reachability or readiness; readiness is measured separately by the node itself.
The vault binding is read/reconciliation-only, and money movement stays behind
the gated runbook executor.

  python Scripts/register_fnb_agent_nodes.py --apply
"""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path

_scripts = str(Path(__file__).resolve().parent)
if _scripts not in sys.path:
    sys.path.insert(0, _scripts)

import _sql_env

sql_connect = _sql_env.connect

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
        "endpoint_host": None,
        "credential_reference": "FNB-CLIENT-ID",
        "certificate_reference": "FNB-TRANSPORT-CERT-PFX",
    },
    {
        "node_id": BANK_NODE_ID,
        "node_side": "BANK_FACING",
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

NODE_UPSERT_SQL = """
MERGE railsync.bank_agent_node WITH (HOLDLOCK) AS t
USING (VALUES (?, N'FNB', N'First National Bank (FirstRand Bank Limited)',
               N'FIRNZAJJ', ?, ?, ?, ?, ?, ?, N'korenet.bank-rail', N'v1',
               ?, ?, ?, ?, ?, 1, 0, SYSUTCDATETIME()))
    AS s (node_id, bank_id, bank_name, bank_swift, node_side, environment,
          region, tenant_id, cluster, namespace, protocol, api_version,
          capabilities, schema_versions, endpoint_host, credential_reference,
          certificate_reference, enabled, production_enabled, registered_at)
ON t.node_id = s.node_id
WHEN MATCHED THEN UPDATE SET
    t.capabilities = s.capabilities,
    t.schema_versions = s.schema_versions,
    t.cluster = s.cluster,
    t.namespace = s.namespace,
    t.credential_reference = s.credential_reference,
    t.certificate_reference = s.certificate_reference,
    t.enabled = s.enabled
WHEN NOT MATCHED THEN INSERT (
    node_id, bank_id, bank_name, bank_swift, node_side, environment, region,
    tenant_id, cluster, namespace, protocol, api_version, capabilities,
    schema_versions, endpoint_host, credential_reference, certificate_reference,
    enabled, production_enabled, registered_at
) VALUES (
    s.node_id, N'FNB', N'First National Bank (FirstRand Bank Limited)',
    N'FIRNZAJJ', s.node_side, s.environment, s.region, s.tenant_id, s.cluster,
    s.namespace, N'korenet.bank-rail', N'v1', s.capabilities, s.schema_versions,
    s.endpoint_host, s.credential_reference, s.certificate_reference,
    1, 0, SYSUTCDATETIME()
);
"""

VAULT_BINDING_UPSERT_SQL = """
MERGE railsync.bank_vault_binding WITH (HOLDLOCK) AS t
USING (VALUES (?, ?, N'FNB', ?, ?, ?, ?, ?, ?, ?, ?))
    AS s (binding_id, node_id, bank_id, vault_id, currency, environment,
          ledger_reference, shadow_reference, settlement_context, permissions,
          reconciliation_policy)
ON t.node_id = s.node_id AND t.vault_id = s.vault_id AND t.currency = s.currency
WHEN MATCHED THEN UPDATE SET
    t.permissions = s.permissions,
    t.reconciliation_policy = s.reconciliation_policy
WHEN NOT MATCHED THEN INSERT (
    binding_id, node_id, bank_id, vault_id, currency, environment,
    ledger_reference, shadow_reference, settlement_context, permissions,
    reconciliation_policy, registered_at
) VALUES (
    s.binding_id, s.node_id, N'FNB', s.vault_id, s.currency, s.environment,
    s.ledger_reference, s.shadow_reference, s.settlement_context, s.permissions,
    s.reconciliation_policy, SYSUTCDATETIME()
);
"""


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
    return _sql_env.to_pyodbc(_sql_env.sql_connection_string())


def _node_parameters(node: dict) -> tuple:
    return (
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
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)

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

    connstr = connection_string()
    write_conn = sql_connect(connstr)
    try:
        with write_conn.cursor() as cur:
            for node in NODES:
                cur.execute(NODE_UPSERT_SQL, _node_parameters(node))
            cur.execute(
                VAULT_BINDING_UPSERT_SQL,
                (
                    str(uuid.uuid4()),
                    KORENET_NODE_ID,
                    VAULT_BINDING["vault_id"],
                    VAULT_BINDING["currency"],
                    ENVIRONMENT,
                    VAULT_BINDING["ledger_reference"],
                    VAULT_BINDING["shadow_reference"],
                    VAULT_BINDING["settlement_context"],
                    json.dumps(VAULT_BINDING["permissions"]),
                    json.dumps(VAULT_BINDING["reconciliation_policy"]),
                ),
            )
        write_conn.commit()
    except Exception:
        write_conn.rollback()
        raise
    finally:
        write_conn.close()

    read_conn = sql_connect(connstr)
    try:
        with read_conn.cursor() as cur:
            cur.execute(
                "SELECT node_id, node_side, enabled, production_enabled, endpoint_host "
                "FROM railsync.bank_agent_node WHERE bank_id='FNB' ORDER BY node_side"
            )
            nodes = [
                dict(
                    zip(
                        (
                            "nodeId",
                            "side",
                            "enabled",
                            "productionEnabled",
                            "endpointHost",
                        ),
                        row,
                    )
                )
                for row in cur.fetchall()
            ]
            cur.execute(
                "SELECT node_id, vault_id, currency, permissions "
                "FROM railsync.bank_vault_binding WHERE bank_id='FNB'"
            )
            bindings = [
                dict(
                    zip(
                        ("nodeId", "vaultId", "currency", "permissions"),
                        (
                            row[0],
                            row[1],
                            row[2],
                            json.loads(row[3]) if isinstance(row[3], str) else row[3],
                        ),
                    )
                )
                for row in cur.fetchall()
            ]
    finally:
        read_conn.rollback()
        read_conn.close()

    print(
        json.dumps({"nodes": nodes, "vaultBindings": bindings}, indent=2, default=str)
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
