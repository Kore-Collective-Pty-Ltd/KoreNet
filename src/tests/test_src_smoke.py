"""GENERATED smoke test — real verification, not a placeholder.

Unit: src (KORE-MOD-01421) — kind module
Produced by Scripts/remediate_estate_gaps.py; extend with
behavioural tests as the module matures.
"""

import json
import os
import xml.etree.ElementTree as ET


def _root():
    d = os.path.dirname(os.path.abspath(__file__))
    while d != os.path.dirname(d):
        if os.path.isfile(os.path.join(d, "estate", "korenet_module_registry.json")):
            return d
        d = os.path.dirname(d)
    return os.getcwd()


ROOT = _root()
UNIT = "src"
PY_FILES = [
    "src/korevault/security_service.py",
    "src/services/workflow/api.py",
    "src/services/workflow/orchestrator.py",
    "src/services/workflow/__init__.py",
    "src/tests/test_src_smoke.py",
]
MANIFESTS = [
    "src/Common.Eventing/Common.Eventing.csproj",
    "src/Common.Eventing.Tests/Common.Eventing.Tests.csproj",
    "src/Explorer.ApiGateway/Explorer.ApiGateway.csproj",
    "src/Kore.ISO20022/Kore.ISO20022.csproj",
    "src/Kore.Shared/Kore.Shared.csproj",
    "src/KoreNet/KoreNet.csproj",
    "src/KoreNet.Activation/KoreNet.Activation.csproj",
    "src/KoreNet.Api.Client/KoreNet.Api.Client.csproj",
    "src/KoreNet.Artifacts/KoreNet.Artifacts.csproj",
    "src/KoreNet.AzureSql/KoreNet.AzureSql.csproj",
    "src/KoreNet.AzureSql.Host/KoreNet.AzureSql.Host.csproj",
    "src/KoreNet.AzureSql.Tests/KoreNet.AzureSql.Tests.csproj",
    "src/KoreNet.Banking.FNB/KoreNet.Banking.FNB.csproj",
    "src/KoreNet.Canonical.Functions/KoreNet.Canonical.Functions.csproj",
    "src/KoreNet.Config/KoreNet.Config.csproj",
    "src/KoreNet.Correspondent.Api/KoreNet.Correspondent.Api.csproj",
    "src/KoreNet.Correspondent.Domain/KoreNet.Correspondent.Domain.csproj",
    "src/KoreNet.Correspondent.Infrastructure/KoreNet.Correspondent.Infrastructure.csproj",
    "src/KoreNet.Correspondent.Workers/KoreNet.Correspondent.Workers.csproj",
    "src/KoreNet.Data/KoreNet.Data.csproj",
    "src/KoreNet.ForensicPack/KoreNet.ForensicPack.csproj",
    "src/KoreNet.Forensics/KoreNet.Forensics.csproj",
    "src/KoreNet.Genesis/KoreNet.Genesis.csproj",
    "src/KoreNet.Ksscp/KoreNet.Ksscp.csproj",
    "src/KoreNet.Ksscp.Functions/KoreNet.Ksscp.Functions.csproj",
    "src/KoreNet.Ksscp.Sidecar/KoreNet.Ksscp.Sidecar.csproj",
    "src/KoreNet.Ksscp.Tests/KoreNet.Ksscp.Tests.csproj",
    "src/KoreNet.LedgerTruth/KoreNet.LedgerTruth.csproj",
    "src/KoreNet.Messaging/KoreNet.Messaging.csproj",
    "src/KoreNet.Observability/KoreNet.Observability.csproj",
    "src/KoreNet.Ops.Dashboard/KoreNet.Ops.Dashboard.csproj",
    "src/KoreNet.Ops.Domain/KoreNet.Ops.Domain.csproj",
    "src/KoreNet.Ops.Workers/KoreNet.Ops.Workers.csproj",
    "src/KoreNet.Posting/KoreNet.Posting.csproj",
    "src/KoreNet.Qgm/KoreNet.Qgm.csproj",
    "src/KoreNet.Qgm.Tests/KoreNet.Qgm.Tests.csproj",
    "src/KoreNet.Recognition/KoreNet.Recognition.csproj",
    "src/KoreNet.Sentinel/KoreNet.Sentinel.csproj",
    "src/KoreNet.SentinelEnforce/KoreNet.SentinelEnforce.csproj",
    "src/KoreNet.Shared.Contracts/KoreNet.Shared.Contracts.csproj",
    "src/KoreNet.Sovereign/KoreNet.Sovereign.csproj",
    "src/KoreNet.Territorial/KoreNet.Territorial.csproj",
    "src/KoreNet.TestClient/KoreNet.TestClient.csproj",
    "src/KoreNet.Tools.Verify/KoreNet.Tools.Verify.csproj",
    "src/KoreNet.TreasuryAssert/KoreNet.TreasuryAssert.csproj",
    "src/KoreNet.TreasuryGrant/KoreNet.TreasuryGrant.csproj",
    "src/KoreNet.Verification/KoreNet.Verification.csproj",
    "src/korenow/package.json",
    "src/korevault/package.json",
    "src/Liquidity.Oracle/Liquidity.Oracle.csproj",
    "src/Liquidity.Oracle.Tests/Liquidity.Oracle.Tests.csproj",
    "src/Liquidity.Reservations/Liquidity.Reservations.csproj",
    "src/Liquidity.Reservations.Tests/Liquidity.Reservations.Tests.csproj",
    "src/modules/KoreNet.Approvals/KoreNet.Approvals.Application/KoreNet.Approvals.Application.csproj",
    "src/modules/KoreNet.Approvals/KoreNet.Approvals.Core/KoreNet.Approvals.Core.csproj",
    "src/modules/KoreNet.Approvals/KoreNet.Approvals.Host/KoreNet.Approvals.Host.csproj",
    "src/modules/KoreNet.Approvals/KoreNet.Approvals.Host.Tests/KoreNet.Approvals.Host.Tests.csproj",
    "src/modules/KoreNet.Approvals/KoreNet.Approvals.Infrastructure/KoreNet.Approvals.Infrastructure.csproj",
    "src/modules/KoreNet.Bankserv.SA/KoreNet.Bankserv.SA.Application/KoreNet.Bankserv.SA.Application.csproj",
    "src/modules/KoreNet.Bankserv.SA/KoreNet.Bankserv.SA.Core/KoreNet.Bankserv.SA.Core.csproj",
    "src/modules/KoreNet.Bankserv.SA/KoreNet.Bankserv.SA.Host/KoreNet.Bankserv.SA.Host.csproj",
    "src/modules/KoreNet.Bankserv.SA/KoreNet.Bankserv.SA.Infrastructure/KoreNet.Bankserv.SA.Infrastructure.csproj",
    "src/modules/KoreNet.Bankserv.SA/KoreNet.Bankserv.SA.Integration/KoreNet.Bankserv.SA.Integration.csproj",
    "src/modules/KoreNet.Cases/KoreNet.Cases.Application/KoreNet.Cases.Application.csproj",
    "src/modules/KoreNet.Cases/KoreNet.Cases.Core/KoreNet.Cases.Core.csproj",
    "src/modules/KoreNet.Cases/KoreNet.Cases.Host/KoreNet.Cases.Host.csproj",
    "src/modules/KoreNet.Cases/KoreNet.Cases.Infrastructure/KoreNet.Cases.Infrastructure.csproj",
    "src/modules/KoreNet.Channel.SA/KoreNet.Channel.SA.Application/KoreNet.Channel.SA.Application.csproj",
    "src/modules/KoreNet.Channel.SA/KoreNet.Channel.SA.Core/KoreNet.Channel.SA.Core.csproj",
    "src/modules/KoreNet.Channel.SA/KoreNet.Channel.SA.Host/KoreNet.Channel.SA.Host.csproj",
    "src/modules/KoreNet.Channel.SA/KoreNet.Channel.SA.Infrastructure/KoreNet.Channel.SA.Infrastructure.csproj",
    "src/modules/KoreNet.Clearing.SA/KoreNet.Clearing.SA.Application/KoreNet.Clearing.SA.Application.csproj",
    "src/modules/KoreNet.Clearing.SA/KoreNet.Clearing.SA.Core/KoreNet.Clearing.SA.Core.csproj",
    "src/modules/KoreNet.Clearing.SA/KoreNet.Clearing.SA.Host/KoreNet.Clearing.SA.Host.csproj",
    "src/modules/KoreNet.Clearing.SA/KoreNet.Clearing.SA.Infrastructure/KoreNet.Clearing.SA.Infrastructure.csproj",
    "src/modules/KoreNet.Compliance.SA/KoreNet.Compliance.SA.Application/KoreNet.Compliance.SA.Application.csproj",
    "src/modules/KoreNet.Compliance.SA/KoreNet.Compliance.SA.Core/KoreNet.Compliance.SA.Core.csproj",
    "src/modules/KoreNet.Compliance.SA/KoreNet.Compliance.SA.Host/KoreNet.Compliance.SA.Host.csproj",
    "src/modules/KoreNet.Compliance.SA/KoreNet.Compliance.SA.Infrastructure/KoreNet.Compliance.SA.Infrastructure.csproj",
    "src/modules/KoreNet.Compliance.SA/KoreNet.Compliance.SA.Tests/KoreNet.Compliance.SA.Tests.csproj",
    "src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Application/KoreNet.GenesisFinalization.Application.csproj",
    "src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Core/KoreNet.GenesisFinalization.Core.csproj",
    "src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Host/KoreNet.GenesisFinalization.Host.csproj",
    "src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Infrastructure/KoreNet.GenesisFinalization.Infrastructure.csproj",
    "src/modules/KoreNet.GLControl.SA/KoreNet.GLControl.SA.Application/KoreNet.GLControl.SA.Application.csproj",
    "src/modules/KoreNet.GLControl.SA/KoreNet.GLControl.SA.Core/KoreNet.GLControl.SA.Core.csproj",
    "src/modules/KoreNet.GLControl.SA/KoreNet.GLControl.SA.Host/KoreNet.GLControl.SA.Host.csproj",
    "src/modules/KoreNet.GLControl.SA/KoreNet.GLControl.SA.Infrastructure/KoreNet.GLControl.SA.Infrastructure.csproj",
    "src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Application/KoreNet.Payments.SA.Application.csproj",
    "src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Core/KoreNet.Payments.SA.Core.csproj",
    "src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Host/KoreNet.Payments.SA.Host.csproj",
    "src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Infrastructure/KoreNet.Payments.SA.Infrastructure.csproj",
    "src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Integration/KoreNet.Payments.SA.Integration.csproj",
    "src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Tests/KoreNet.Payments.SA.Tests.csproj",
    "src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Application/KoreNet.PostGenesisVerification.Application.csproj",
    "src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Core/KoreNet.PostGenesisVerification.Core.csproj",
    "src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Host/KoreNet.PostGenesisVerification.Host.csproj",
    "src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Infrastructure/KoreNet.PostGenesisVerification.Infrastructure.csproj",
    "src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Application/KoreNet.PreGenesisReadiness.Application.csproj",
    "src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Core/KoreNet.PreGenesisReadiness.Core.csproj",
    "src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Host/KoreNet.PreGenesisReadiness.Host.csproj",
    "src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Infrastructure/KoreNet.PreGenesisReadiness.Infrastructure.csproj",
    "src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Tests/KoreNet.PreGenesisReadiness.Tests.csproj",
    "src/modules/KoreNet.Runbooks.Abstractions/KoreNet.Runbooks.Abstractions.csproj",
    "src/modules/KoreNet.Sentinel.SA/KoreNet.Sentinel.SA.Core/KoreNet.Sentinel.SA.Core.csproj",
    "src/modules/KoreNet.Sentinel.SA/KoreNet.Sentinel.SA.Host/KoreNet.Sentinel.SA.Host.csproj",
    "src/modules/KoreNet.Treasury.SA/KoreNet.Treasury.SA.Application/KoreNet.Treasury.SA.Application.csproj",
    "src/modules/KoreNet.Treasury.SA/KoreNet.Treasury.SA.Core/KoreNet.Treasury.SA.Core.csproj",
    "src/modules/KoreNet.Treasury.SA/KoreNet.Treasury.SA.Host/KoreNet.Treasury.SA.Host.csproj",
    "src/modules/KoreNet.Treasury.SA/KoreNet.Treasury.SA.Infrastructure/KoreNet.Treasury.SA.Infrastructure.csproj",
    "src/modules/KoreNet.VisibilityEngine.SA/KoreNet.VisibilityEngine.SA.Application/KoreNet.VisibilityEngine.SA.Application.csproj",
    "src/modules/KoreNet.VisibilityEngine.SA/KoreNet.VisibilityEngine.SA.Core/KoreNet.VisibilityEngine.SA.Core.csproj",
    "src/modules/KoreNet.VisibilityEngine.SA/KoreNet.VisibilityEngine.SA.Host/KoreNet.VisibilityEngine.SA.Host.csproj",
    "src/modules/KoreNet.VisibilityEngine.SA/KoreNet.VisibilityEngine.SA.Infrastructure/KoreNet.VisibilityEngine.SA.Infrastructure.csproj",
    "src/modules/KoreNet.Workspace/KoreNet.Workspace.Application/KoreNet.Workspace.Application.csproj",
    "src/modules/KoreNet.Workspace/KoreNet.Workspace.Core/KoreNet.Workspace.Core.csproj",
    "src/modules/KoreNet.Workspace/KoreNet.Workspace.Host/KoreNet.Workspace.Host.csproj",
    "src/modules/KoreNet.Workspace/KoreNet.Workspace.Host.Tests/KoreNet.Workspace.Host.Tests.csproj",
    "src/modules/KoreNet.Workspace/KoreNet.Workspace.Infrastructure/KoreNet.Workspace.Infrastructure.csproj",
    "src/Reconciliation.Engine/Reconciliation.Engine.csproj",
    "src/Reconciliation.Engine.Tests/Reconciliation.Engine.Tests.csproj",
    "src/Settlement.RoutePlanner/Settlement.RoutePlanner.csproj",
    "src/Settlement.RoutePlanner.Tests/Settlement.RoutePlanner.Tests.csproj",
    "src/Settlement.StateMachine/Settlement.StateMachine.csproj",
    "src/Settlement.StateMachine.Tests/Settlement.StateMachine.Tests.csproj",
]


def test_python_files_compile():
    for rel in PY_FILES:
        src = open(
            os.path.join(ROOT, rel), encoding="utf-8-sig", errors="replace"
        ).read()
        compile(src, rel, "exec")


def test_manifests_parse():
    for rel in MANIFESTS:
        full = os.path.join(ROOT, rel)
        if rel.lower().endswith(".csproj"):
            ET.parse(full)
        elif rel.lower().endswith("package.json"):
            assert isinstance(json.load(open(full, encoding="utf-8")), dict)


def test_unit_path_exists():
    assert os.path.exists(os.path.join(ROOT, UNIT))
