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
import re
import subprocess
import uuid

import sys as _sqle_sys, pathlib as _sqle_plib
for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
    if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
        _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                      try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                      sql_errors as _sql_errors)  # noqa: E402

DATABASE = "korenet_fabric"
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


def connection_string() -> str:
    raw = subprocess.run(
        [
            "kubectl",
            "--context",
            "akskoreneet",
            "-n",
            "korenet-copilot",
            "get",
            "secret",
            "mcp-postgres-db",
            "-o",
            "jsonpath={.data.SQL_CONNECTION_STRING}",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    conn = base64.b64decode(raw).decode()
    return re.sub(r"/([A-Za-z0-9_\-]+)(\?|$)", f"/{DATABASE}\\2", conn, count=1)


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

    with _sql_connect(connection_string()) as conn, conn.cursor() as cur:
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
                    ?,'FNB','First National Bank (FirstRand Bank Limited)','FIRNZAJJ',
                    ?,?,?,?,?,?,'korenet.bank-rail','v1',?,?,?,?,?,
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
            """
            INSERT INTO railsync.bank_vault_binding (
                binding_id, node_id, bank_id, vault_id, currency, environment,
                ledger_reference, shadow_reference, settlement_context,
                permissions, reconciliation_policy
            ) VALUES (?,?,'FNB',?,?,?,?,?,?,?,?)
            ON CONFLICT (node_id, vault_id, currency) DO UPDATE SET
                permissions = EXCLUDED.permissions,
                reconciliation_policy = EXCLUDED.reconciliation_policy
            """,
            (
                str(uuid.uuid4()),
                KORENET_NODE_ID,
                VAULT_BINDING["vault_id"],
                VAULT_BINDING["currency"],
                ENVIRONMENT,
                VAULT_BINDING["ledger_reference"],
                VAULT_BINDING["shadow_reference"],
                VAULT_BINDING["settlement_context"],
                VAULT_BINDING["permissions"],
                json.dumps(VAULT_BINDING["reconciliation_policy"]),
            ),
        )

    with _sql_connect(connection_string()) as conn, conn.cursor() as cur:
        cur.execute("SET TRANSACTION READ ONLY")
        cur.execute(
            "SELECT node_id, node_side, enabled, production_enabled, endpoint_host "
            "FROM railsync.bank_agent_node WHERE bank_id='FNB' ORDER BY node_side"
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
            "SELECT node_id, vault_id, currency, permissions "
            "FROM railsync.bank_vault_binding WHERE bank_id='FNB'"
        )
        bindings = [
            dict(zip(("nodeId", "vaultId", "currency", "permissions"), r))
            for r in cur.fetchall()
        ]

    print(
        json.dumps({"nodes": nodes, "vaultBindings": bindings}, indent=2, default=str)
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
