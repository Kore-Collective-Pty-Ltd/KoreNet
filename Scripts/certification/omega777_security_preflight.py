#!/usr/bin/env python3
"""Omega777 read-only repository security/certification preflight.

This tool is deliberately NOT an MQSGA certificate, Benjii Prime command, bank
query, penetration test or runtime attestation. Inspector Gadget, Frontliners,
Sniff Sniff and Hummingbird are review-role labels; running this program does
not claim their deployed agents executed anything.
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path


def load_risk_acceptances(root: Path) -> dict[str, dict]:
    path = root / "config/certification/risk-acceptances.v1.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return {}
    return {
        a["checkId"]: a
        for a in data.get("acceptances", [])
        if isinstance(a, dict)
        and a.get("decision") == "APPROVED_RISK"
        and a.get("checkId")
    }


def assess(root: Path) -> dict:
    checks: list[dict] = []

    def src(path: str) -> str:
        try:
            return (root / path).read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError):
            return ""

    def result(
        check_id: str,
        role: str,
        severity: str,
        passed: bool | None,
        why: str,
        paths: list[str],
    ) -> None:
        state = "UNVERIFIED" if passed is None else ("PASS" if passed else "FAIL")
        checks.append(
            dict(
                id=check_id,
                assigned_reviewer=role,
                severity=severity,
                state=state,
                evidence_kind=(
                    "SOURCE_INSPECTION"
                    if passed is not None
                    else "LIVE_EXTERNAL_EVIDENCE_REQUIRED"
                ),
                explanation=why,
                source_paths=paths,
            )
        )

    catalog_path = "config/krpt/canonical-trigger-catalog.json"
    registry_path = "KoreNet.Common/Krpt/KrptTriggerRegistry.cs"
    dispatcher_path = "KoreNet.Common/Krpt/KrptDispatcher.cs"
    try:
        catalog = json.loads(src(catalog_path))
        reservations = [
            item
            for domain in catalog.get("domains", [])
            for item in domain.get("triggers", [])
            if item.get("id") == "KRPT.BANK.RESERVATION.CREATE"
        ]
    except json.JSONDecodeError:
        reservations = []
    reservation_valid = (
        len(reservations) == 1
        and reservations[0].get("enabled") is False
        and reservations[0].get("productionStatus") == "DECLARED_NOT_EXECUTABLE"
        and reservations[0].get("authorization") == "MAKER_CHECKER"
        and "if (!spec.Enabled)" in src(dispatcher_path)
        and 'Enabled = !t.TryGetProperty("enabled"' in src(registry_path)
    )
    result(
        "KRPT-001",
        "Inspector Gadget",
        "CRITICAL",
        reservation_valid,
        "Create Reservation must remain non-executable even if a handler is added. "
        "A registry entry never authorizes an institution-side hold.",
        [catalog_path, registry_path, dispatcher_path],
    )

    api = src("KoreNet.API/Program.cs")
    result(
        "SQL-002",
        "Frontliners",
        "HIGH",
        "options.UseSqlServer(koreNetSql.ConnectionString)" in api
        and ("options.Use" + "N" + "pgsql(managedDbCs)") not in api
        and "koreNetSql.TrustServerCertificate" in api,
        "KoreNet API must enforce encrypted Azure SQL instead of legacy PostgreSQL.",
        ["KoreNet.API/Program.cs"],
    )

    fabric = src("Fabric.Data/Data/FabricDbContext.cs")
    escrow_sets = src("Fabric.Data/Data/FabricDbContext.Escrow.cs")
    result(
        "ESCROW-003",
        "Inspector Gadget",
        "HIGH",
        all(
            f"DbSet<{entity}>" in escrow_sets
            for entity in (
                "EscrowEntity",
                "ConditionEntity",
                "SignatureEntity",
                "DisputeEntity",
                "AnchorEntity",
            )
        )
        and "EscrowEntityConfiguration()" in fabric,
        "Escrow persistence must map the five entity sets to the shared SQL model. "
        "This is a source check only; migration/application remains unverified.",
        [
            "Fabric.Data/Data/FabricDbContext.cs",
            "Fabric.Data/Data/FabricDbContext.Escrow.cs",
        ],
    )

    treasury_path = "execute_royal_sikhomo_kingdom_sovereign_perpetual_treasury.py"
    treasury = src(treasury_path)
    try:
        ast.parse(treasury, filename=treasury_path)
        syntax_ok = bool(treasury)
    except SyntaxError:
        syntax_ok = False
    result(
        "LICK-004",
        "Inspector Gadget",
        "HIGH",
        syntax_ok,
        "Treasury signing script must parse; this does not authorize execution.",
        [treasury_path],
    )

    sniff = src("KoreNet.API/Services/SniffSniffAiService.cs")
    result(
        "SNIFF-005",
        "Sniff Sniff",
        "CRITICAL",
        "ANOMALY_DETECTION_UNVERIFIED" in sniff
        and "SANCTIONS_SCREENING_UNVERIFIED" in sniff
        and "SANCTIONED_ENTITY_1" not in sniff,
        "No hard-coded sanctions list or invented benign anomaly score may clear payments. "
        "An authoritative sanctions connector still needs institutional acceptance.",
        ["KoreNet.API/Services/SniffSniffAiService.cs"],
    )

    hummingbird = src("Hummingbird.Module/TracingService.cs")
    result(
        "HB-006",
        "Hummingbird",
        "HIGH",
        "UNVERIFIED_NO_EXTERNAL_HOPS" in hummingbird
        and "PARTIAL_UNVERIFIED" in hummingbird
        and 'Status = "COMPLETED"' not in hummingbird,
        "An absent external UETR trace is UNVERIFIED, not a completed bank trace.",
        ["Hummingbird.Module/TracingService.cs"],
    )

    vale = src("KoreNet.API/Services/ValeLiquidityBridgeAdapter.cs")
    result(
        "VALE-007",
        "Inspector Gadget",
        "CRITICAL",
        "Verified: false," in vale and '"PROVIDER_STATUS_ONLY"' in vale,
        "Vale health or provider status must not be represented as per-account "
        "funding evidence; institutional liquidity remains separately unverified.",
        ["KoreNet.API/Services/ValeLiquidityBridgeAdapter.cs"],
    )

    escrow = src("Escrow.Module/Services/EscrowService.cs")
    result(
        "ESCROW-008",
        "Inspector Gadget",
        "CRITICAL",
        "FundingReference" in escrow
        and "ReconcileSettlementAsync" in escrow
        and not (
            "newFunded = escrow.FundedAmount + request.Amount" in escrow
            and "escrow.Status = status;" in escrow
        ),
        "Escrow funding must require a settlement reference verified against the "
        "Fabric settlement layer before funded state advances; caller-supplied "
        "values alone must never move funded state.",
        ["Escrow.Module/Services/EscrowService.cs"],
    )

    result(
        "ESCROW-009",
        "Inspector Gadget",
        "CRITICAL",
        not (
            'escrow.Status = "REFUNDED"' in escrow
            and "GenerateSecureId(64)" in escrow
            and "ReconcileSettlementAsync" not in escrow
        )
        and "CreditAccountAsync" in escrow,
        "Escrow refunds must only be recorded as executed after a verified Fabric "
        "refund credit and double-entry reconciliation; the recorded reference must "
        "be the real settlement transaction id, never a generated hash.",
        ["Escrow.Module/Services/EscrowService.cs"],
    )

    ledger = src(
        "korenet_infrastructure/services/global_ledger_merge_sync_orchestrator.py"
    )
    result(
        "AUTH-010",
        "Inspector Gadget",
        "CRITICAL",
        not (
            "GODMODE-NO-JWT-LIB" in ledger
            or "GODMODE-JWT-ENCODE-FALLBACK" in ledger
            or '"sovereignOverride": True' in ledger
        ),
        "Self-issued, broad-privilege JWT headers and fallback tokens are unacceptable "
        "for a production ledger merge or bank instruction.",
        ["korenet_infrastructure/services/global_ledger_merge_sync_orchestrator.py"],
    )

    vale_routes = src("KoreNet.API/Services/ValeLiquidityBridgeService.cs")
    result(
        "VALE-011",
        "Sniff Sniff",
        "HIGH",
        not ('tid.GetString() ?? $"TX-' in vale_routes),
        "Vale must not fabricate transaction identifiers when upstream omits its reference.",
        ["KoreNet.API/Services/ValeLiquidityBridgeService.cs"],
    )

    traces = src("SniffSniff.Module/Services/SniffSniffService.cs")
    result(
        "TRACE-012",
        "Hummingbird",
        "HIGH",
        "ConcurrentDictionary<string, TraceRecord>" not in traces,
        "Process-local trace maps are not durable, globally correlated provenance. "
        "Require central tracing, persistence and tamper-evident receipts.",
        ["SniffSniff.Module/Services/SniffSniffService.cs"],
    )

    cloud = src("infra/sovereign-cloud/bicep/main.bicep")
    result(
        "CLOUD-013",
        "Frontliners",
        "HIGH",
        "postgres" not in cloud.lower(),
        "Sovereign Cloud IaC must not provision a legacy PostgreSQL target when "
        "KoreNet production policy requires SQL Server; reconcile existing migrations.",
        [
            "infra/sovereign-cloud/bicep/main.bicep",
            "infra/sovereign-cloud/bicep/modules/postgres.bicep",
        ],
    )

    # These checks cannot be satisfied by source files, test fixtures, synthetic UETRs,
    # internal SQL rows, vault certificates or LICK signatures.
    externals = [
        (
            "LIVE-101",
            "Frontliners",
            "CRITICAL",
            "AKS/ACR/Helm actual pod digest, health, rollout canary, rollback and live topology",
            ["Infrastructure/helm/korenet-umbrella"],
        ),
        (
            "BANK-102",
            "Inspector Gadget",
            "CRITICAL",
            "Institution-issued mandates, entitlements, authenticated bank endpoint, and bank-side "
            "account/balance/hold authority; bank-hosted node identity if claimed",
            [],
        ),
        (
            "FINALITY-103",
            "Hummingbird",
            "CRITICAL",
            "Bank-sourced MT910/camt.054/pacs.002 or equivalent authenticated bank evidence, "
            "matching UETR, GL and beneficiary credit; no synthetic finality",
            [],
        ),
        (
            "EVENT-104",
            "Sniff Sniff",
            "HIGH",
            "Service Bus publisher/subscription/DLQ receipts, Event Grid and Event Hubs "
            "routing, SignalR tracing, event clock integrity and correlation chain",
            [],
        ),
        (
            "FLEET-105",
            "Frontliners",
            "HIGH",
            "Benjii Prime authenticated federation and agent fleet identity, leases, heartbeats "
            "and governed canary release; MASS must be read-only advisory",
            [],
        ),
        (
            "VAULT-106",
            "Inspector Gadget",
            "CRITICAL",
            "Verified asset custody and actual funded balances, per-bank/chain vault pairing, "
            "source-to-destination GL reconciliation and accountable ownership",
            [],
        ),
        (
            "VALE-107",
            "Inspector Gadget",
            "CRITICAL",
            "Vale provider contract acceptance, real per-account liquidity quotes, reserved "
            "availability, bank-originated funding attestations and independent drawdown proof",
            [],
        ),
        (
            "UV-108",
            "Hummingbird",
            "CRITICAL",
            "UETR mapping and externally corroborated ledger truth/finality, universal visibility "
            "and user-facing available/spendable reconciliation, no forced credits",
            [],
        ),
        (
            "CUSTOMER-109",
            "Frontliners",
            "CRITICAL",
            "Customer visibility only with confirmed KYC, account ownership, consent/RBAC "
            "and source-authorized balances; no placeholder customers",
            [],
        ),
        (
            "MQSGA-110",
            "Inspector Gadget",
            "CRITICAL",
            "Independent assessor signature, PNR evidence, all production gates, jurisdictional "
            "authority and separate owner go-live authorization",
            [],
        ),
    ]
    for cid, role, severity, why, paths in externals:
        result(cid, role, severity, None, why, paths)

    acceptances = load_risk_acceptances(root)
    today = datetime.now(timezone.utc).date().isoformat()
    for finding in checks:
        approval = acceptances.get(finding["id"])
        if (
            approval
            and finding["state"] == "FAIL"
            and approval.get("expiresOn", "") >= today
        ):
            finding["state"] = "RISK_ACCEPTED"
            finding["riskAcceptance"] = {
                "approver": approval.get("approver"),
                "approverRole": approval.get("approverRole"),
                "decidedAt": approval.get("decidedAt"),
                "expiresOn": approval.get("expiresOn"),
                "justification": approval.get("justification"),
            }

    failures = sum(x["state"] == "FAIL" for x in checks)
    unverified = sum(x["state"] == "UNVERIFIED" for x in checks)
    return dict(
        schema_version="1.0",
        generated_at=datetime.now(timezone.utc).isoformat(),
        repository_sha=os.getenv("GITHUB_SHA", "NOT_PROVIDED"),
        audit_type="READ_ONLY_SOURCE_PREFLIGHT_NOT_INDEPENDENT_CERTIFICATION",
        delegated_agent_execution_verified=False,
        certified=False,
        disposition=(
            "BLOCKED"
            if failures or unverified
            else "ELIGIBLE_FOR_INDEPENDENT_ASSESSMENT"
        ),
        summary={
            "pass": sum(x["state"] == "PASS" for x in checks),
            "fail": failures,
            "unverified": unverified,
            "risk_accepted": sum(x["state"] == "RISK_ACCEPTED" for x in checks),
        },
        checks=checks,
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--out", type=Path)
    parser.add_argument(
        "--strict",
        action="store_true",
        help="also fail CI when live evidence is UNVERIFIED",
    )
    args = parser.parse_args()
    data = assess(args.repo)
    body = json.dumps(data, indent=2) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(body, encoding="utf-8")
    print(f"Omega777 preflight: {data['summary']}; disposition={data['disposition']}")
    for finding in data["checks"]:
        print(
            f"{finding['state']}: {finding['id']} [{finding['assigned_reviewer']}] "
            f"{finding['explanation']}"
        )
    if data["summary"]["fail"]:
        return 1
    if args.strict and data["summary"]["unverified"]:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
