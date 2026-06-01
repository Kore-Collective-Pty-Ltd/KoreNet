using Common.Fabric.Audit;
using Common.Fabric.Security;
using CoreBanking.Connectors.Module.Abstractions;
using CoreBanking.Connectors.Module.Services;
using FluentAssertions;
using KORS.GoLive.Module.Models;
using KORS.GoLive.Module.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KORS.GoLive.Module.Tests;

public sealed class GoLiveOrchestratorFailGateTests
{
    [Fact]
    public async Task ExecuteGoLiveAsync_halts_at_section_17_when_bank_deployment_is_incomplete()
    {
        var harness = new OrchestratorHarness();
        harness.BankDeployment
            .Setup(service => service.DeployAllBanksAsync(It.IsAny<CancellationToken>()))
            .ReturnsAsync(new GlobalBankDeploymentResult
            {
                TotalBanks = 2,
                SuccessfulDeployments = 1,
                TotalAccounts = 18,
                TotalVaultsPaired = 10,
                InfinityCorridorsActive = 2,
                Omega777FullyActive = true
            });

        var act = () => harness.Orchestrator.ExecuteGoLiveAsync();

        await act.Should().ThrowAsync<InvalidOperationException>()
            .WithMessage("*GO-LIVE HALTED: Bank deployment incomplete*");
        harness.CrossValidation.Verify(service => service.OnSectionCompleteAsync(
            17,
            "GlobalBankDeployment",
            false,
            It.Is<Dictionary<string, object>>(data => data.ContainsKey("error")),
            It.IsAny<CancellationToken>()), Times.Once);
        harness.EntityMerge.Verify(service => service.MergeAllEntitiesAsync(It.IsAny<GlobalBankDeploymentResult>(), It.IsAny<CancellationToken>()), Times.Never);
        harness.GenesisRerun.Verify(service => service.ExecuteGenesisRerunAsync(It.IsAny<DateTime>(), It.IsAny<CancellationToken>()), Times.Never);
    }

    [Fact]
    public async Task ExecuteGoLiveAsync_halts_at_section_18_when_entity_merge_is_not_fully_synced()
    {
        var harness = new OrchestratorHarness();
        harness.EntityMerge
            .Setup(service => service.MergeAllEntitiesAsync(It.IsAny<GlobalBankDeploymentResult>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new GlobalEntityMergeResult
            {
                AccountsMerged = 18,
                VaultsMerged = 10,
                CorridorsMerged = 2,
                ConnectorsMerged = 2,
                UetrRailsMerged = 2,
                UvRailsMerged = 2,
                LedgerRailsMerged = 2,
                Omega777Synced = true,
                AllEntitiesSynced = false
            });

        var act = () => harness.Orchestrator.ExecuteGoLiveAsync();

        await act.Should().ThrowAsync<InvalidOperationException>()
            .WithMessage("*GO-LIVE HALTED: Global entity merge did not fully sync all entities.*");
        harness.CrossValidation.Verify(service => service.OnSectionCompleteAsync(
            18,
            "GlobalEntityMerge",
            false,
            It.Is<Dictionary<string, object>>(data => data.ContainsKey("error")),
            It.IsAny<CancellationToken>()), Times.Once);
        harness.Orchestration.Verify(service => service.RunAllOrchestrationsAsync(
            It.IsAny<GlobalBankDeploymentResult>(),
            It.IsAny<GlobalEntityMergeResult>(),
            It.IsAny<CancellationToken>()), Times.Never);
        harness.GenesisRerun.Verify(service => service.ExecuteGenesisRerunAsync(It.IsAny<DateTime>(), It.IsAny<CancellationToken>()), Times.Never);
    }

    [Fact]
    public async Task ExecuteGoLiveAsync_halts_at_section_19_when_global_orchestration_fails()
    {
        var harness = new OrchestratorHarness();
        harness.Orchestration
            .Setup(service => service.RunAllOrchestrationsAsync(
                It.IsAny<GlobalBankDeploymentResult>(),
                It.IsAny<GlobalEntityMergeResult>(),
                It.IsAny<CancellationToken>()))
            .ReturnsAsync(new OrchestrationRunResult
            {
                TotalOrchestrations = 38,
                VaultOrchestrations = 3,
                AccountOrchestrations = 6,
                LedgerOrchestrations = 3,
                CorridorOrchestrations = 4,
                Success = false
            });

        var act = () => harness.Orchestrator.ExecuteGoLiveAsync();

        await act.Should().ThrowAsync<InvalidOperationException>()
            .WithMessage("*GO-LIVE HALTED: Global orchestration did not complete successfully.*");
        harness.CrossValidation.Verify(service => service.OnSectionCompleteAsync(
            19,
            "GlobalOrchestration",
            false,
            It.Is<Dictionary<string, object>>(data => data.ContainsKey("error")),
            It.IsAny<CancellationToken>()), Times.Once);
        harness.GenesisRerun.Verify(service => service.ExecuteGenesisRerunAsync(It.IsAny<DateTime>(), It.IsAny<CancellationToken>()), Times.Never);
        harness.LedgerMerge.Verify(service => service.MergeAllCorridorsAsync(It.IsAny<CancellationToken>()), Times.Never);
    }

    [Fact]
    public async Task ExecuteGoLiveAsync_halts_at_section_16_when_final_report_has_outstanding_incidents()
    {
        var harness = new OrchestratorHarness();
        var reportWithIncidents = new GoLiveReport(
            ReportId: "test-report-incidents",
            GeneratedAt: DateTime.UtcNow,
            GlobalAutonomyState: GlobalAutonomyStates.ACTIVE,
            ConnectorsDeployed: new List<string> { "SWIFT" },
            CorridorsActivated: new List<string> { "USD-ZAR" },
            TransactionsRecovered: 100,
            LedgerRepairsExecuted: 5,
            ForceLocalPostingSucceeded: 2,
            OutstandingIncidents: new List<string> { "Corridor USD-ZAR blocked: insufficient liquidity" },
            SystemValidation: new SystemValidationResult(true, DateTime.UtcNow, new Dictionary<string, ComponentHealth>(), new Dictionary<string, InfrastructureHealth>()),
            GenesisReport: new GenesisCompletionReport(
                "genesis-1",
                DateTime.UtcNow.AddMinutes(-5),
                DateTime.UtcNow,
                new Dictionary<string, decimal>(),
                new Dictionary<string, decimal>(),
                new Dictionary<string, decimal>(),
                1,
                true),
            LedgerSnapshots: new List<CanonicalLedgerView>(),
            CorridorActivations: new List<CorridorActivationResult>(),
            MonitoringLoops: new List<MonitoringLoopState>(),
            ControlHandover: new ControlHandoverResult(
                true,
                "handover-1",
                "Sentinel",
                new List<string>(),
                new List<string>(),
                new List<string>(),
                DateTime.UtcNow),
            SentinelState: "ARMED_ACTIVE",
            GbccState: "ARMED_ACTIVE",
            KorsState: "ARMED_ACTIVE",
            LickSignature: "test-sig",
            AuditAnchorHash: "test-hash");

        harness.ReportService
            .Setup(service => service.GenerateReportAsync(It.IsAny<GoLiveReportInput>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(reportWithIncidents);

        var act = () => harness.Orchestrator.ExecuteGoLiveAsync();

        await act.Should().ThrowAsync<InvalidOperationException>()
            .WithMessage("*GO-LIVE HALTED: Final report contains outstanding incidents*");
        harness.CrossValidation.Verify(service => service.OnSectionCompleteAsync(
            16,
            "FinalReport",
            false,
            It.Is<Dictionary<string, object>>(data => data.ContainsKey("error")),
            It.IsAny<CancellationToken>()), Times.Once);
    }

    [Fact]
    public async Task ExecuteGoLiveAsync_halts_at_section_16_when_cross_validation_fails()
    {
        var harness = new OrchestratorHarness();
        var failedCrossValidation = new GoLiveCrossValidationResult
        {
            ReportId = "test-report-1",
            AllValid = false,
            LickMatrix = new LickVariantMatrix(),
            UvBroadcast = new UvBroadcastSummary(),
            ServiceBusSummary = new ServiceBusGoLiveSummary(),
            GraphApiSummary = new GraphApiGoLiveSummary(),
            TotalLickSignatures = 10,
            TotalUvEvents = 5,
            TotalServiceBusMessages = 3,
            TotalGraphNotifications = 2,
            ValidatedAt = DateTime.UtcNow
        };

        harness.CrossValidation
            .Setup(service => service.OnReportGeneratedAsync(It.IsAny<GoLiveReport>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(failedCrossValidation);

        var act = () => harness.Orchestrator.ExecuteGoLiveAsync();

        await act.Should().ThrowAsync<InvalidOperationException>()
            .WithMessage("*GO-LIVE HALTED: Cross-validation did not fully validate the final report.*");
        harness.CrossValidation.Verify(service => service.OnSectionCompleteAsync(
            16,
            "FinalReport",
            false,
            It.Is<Dictionary<string, object>>(data => data.ContainsKey("error")),
            It.IsAny<CancellationToken>()), Times.Once);
    }

    private sealed class OrchestratorHarness
    {
        public Mock<ISystemValidationService> SystemValidation { get; } = new();
        public Mock<IConnectorRegistryService> ConnectorRegistry { get; } = new();
        public Mock<IInstitutionalAuthorityService> AuthorityService { get; } = new();
        public Mock<IGlobalTransactionDiscoveryService> DiscoveryService { get; } = new();
        public Mock<IGlobalCorrelationGraphService> CorrelationGraph { get; } = new();
        public Mock<IGenesisRerunService> GenesisRerun { get; } = new();
        public Mock<ICanonicalLedgerMergeService> LedgerMerge { get; } = new();
        public Mock<ILedgerRemediationService> Remediation { get; } = new();
        public Mock<IGlobalPaymentRecoveryService> Recovery { get; } = new();
        public Mock<IBankArtifactAutomationService> ArtifactAutomation { get; } = new();
        public Mock<IParityValidationService> ParityValidation { get; } = new();
        public Mock<ICorridorActivationService> CorridorActivation { get; } = new();
        public Mock<IPermanentMonitoringService> Monitoring { get; } = new();
        public Mock<IAutonomousControlHandoverService> Handover { get; } = new();
        public Mock<IGoLiveReportService> ReportService { get; } = new();
        public Mock<IGoLiveCrossValidationService> CrossValidation { get; } = new();
        public Mock<IGlobalBankDeploymentService> BankDeployment { get; } = new();
        public Mock<IGlobalEntityMergeService> EntityMerge { get; } = new();
        public Mock<IGlobalOrchestrationService> Orchestration { get; } = new();
        public Mock<ILickSigner> LickSigner { get; } = new();
        public Mock<IAuditTrail> AuditTrail { get; } = new();
        public GoLiveOrchestrator Orchestrator { get; }

        public OrchestratorHarness()
        {
            var defaultLedgerSnapshot = new CanonicalLedgerView(
                "snapshot-1",
                "USD-ZAR",
                new LedgerLayerState("RAIL", 100m, "USD", DateTime.UtcNow, 1, "SWIFT"),
                new LedgerLayerState("CORE", 100m, "USD", DateTime.UtcNow, 1, "CORE"),
                new LedgerLayerState("GL", 100m, "USD", DateTime.UtcNow, 1, "GL"),
                new LedgerLayerState("NOSTRO", 100m, "USD", DateTime.UtcNow, 1, "NOSTRO"),
                new LedgerLayerState("VAULT", 100m, "USD", DateTime.UtcNow, 1, "VAULT"),
                new DriftScore("USD-ZAR", DriftGrades.PASS, 0m, 0m, new List<DriftDetail>(), true),
                DateTime.UtcNow);
            var defaultParityResult = new ParityValidationResult(
                "parity-1",
                "USD-ZAR",
                true,
                new Dictionary<string, decimal> { ["RAIL"] = 100m, ["CORE"] = 100m },
                0m,
                new List<ParityCheck>(),
                DateTime.UtcNow);
            var defaultCorridorActivation = new CorridorActivationResult(
                "USD-ZAR",
                true,
                DriftGrades.PASS,
                true,
                true,
                DateTime.UtcNow);

            SystemValidation
                .Setup(service => service.ValidateAllSystemsAsync(It.IsAny<CancellationToken>()))
                .ReturnsAsync(new SystemValidationResult(
                    true,
                    DateTime.UtcNow,
                    new Dictionary<string, ComponentHealth>(),
                    new Dictionary<string, InfrastructureHealth>()));

            ConnectorRegistry
                .Setup(service => service.CheckAllHealthAsync(It.IsAny<CancellationToken>()))
                .ReturnsAsync(new Dictionary<string, ConnectorHealthResult>
                {
                    ["SWIFT"] = new(
                        true,
                        "swift-1",
                        "SWIFT",
                        "1.0.0",
                        DateTime.UtcNow,
                        null,
                        null)
                });

            AuthorityService
                .Setup(service => service.SyncAllInstitutionsAsync(It.IsAny<CancellationToken>()))
                .ReturnsAsync(new List<InstitutionalAuthorityProfile>());

            DiscoveryService
                .Setup(service => service.DiscoverAllTransactionsAsync(It.IsAny<DateTime>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new GlobalTransactionDiscoveryIndex(
                    "idx-1",
                    new DateTime(2020, 1, 1, 0, 0, 0, DateTimeKind.Utc),
                    DateTime.UtcNow,
                    1,
                    new Dictionary<string, long> { ["Rail_SWIFT"] = 1 },
                    new Dictionary<string, long> { ["SWIFT"] = 1 },
                    new Dictionary<string, long> { ["USD-ZAR"] = 1 },
                    DateTime.UtcNow));

            CorrelationGraph
                .Setup(service => service.BuildCorrelationGraphAsync(It.IsAny<CancellationToken>()))
                .ReturnsAsync(new GlobalTopologyGraph(
                    "graph-1",
                    new List<TopologyNode> { new("n1", "COUNTRY", "South Africa") },
                    new List<TopologyEdge> { new("e1", "n1", "n1", "LINK") },
                    DateTime.UtcNow));

            GenesisRerun
                .Setup(service => service.ExecuteGenesisRerunAsync(It.IsAny<DateTime>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new GenesisCompletionReport(
                    "genesis-1",
                    new DateTime(2020, 1, 1, 0, 0, 0, DateTimeKind.Utc),
                    DateTime.UtcNow,
                    new Dictionary<string, decimal> { ["USD-ZAR"] = 100m },
                    new Dictionary<string, decimal> { ["USD-ZAR"] = 100m },
                    new Dictionary<string, decimal> { ["USD-ZAR"] = 100m },
                    1,
                    true));

            LedgerMerge
                .Setup(service => service.MergeAllCorridorsAsync(It.IsAny<CancellationToken>()))
                .ReturnsAsync(new List<CanonicalLedgerView> { defaultLedgerSnapshot });

            Remediation
                .Setup(service => service.RemediateAllAsync(It.IsAny<List<CanonicalLedgerView>>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new List<LedgerRemediationResult>
                {
                    new(
                        "remediation-1",
                        "USD-ZAR",
                        new List<RepairAction>(),
                        0,
                        0,
                        0,
                        DateTime.UtcNow)
                });

            Recovery
                .Setup(service => service.ExecuteRecoverySweepAsync(It.IsAny<CancellationToken>()))
                .ReturnsAsync(new PaymentRecoveryResult(
                    "recovery-1",
                    1,
                    1,
                    0,
                    0,
                    new List<RecoveryAction>(),
                    DateTime.UtcNow));

            ArtifactAutomation
                .Setup(service => service.AutomateArtifactRequestsAsync(It.IsAny<CancellationToken>()))
                .ReturnsAsync(new List<ArtifactRequest>());

            ParityValidation
                .Setup(service => service.ValidateAllParityAsync(It.IsAny<List<CanonicalLedgerView>>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new List<ParityValidationResult> { defaultParityResult });

            CorridorActivation
                .Setup(service => service.ActivateCorridorsAsync(
                    It.IsAny<List<CanonicalLedgerView>>(),
                    It.IsAny<List<ParityValidationResult>>(),
                    It.IsAny<CancellationToken>()))
                .ReturnsAsync(new List<CorridorActivationResult> { defaultCorridorActivation });

            Monitoring
                .Setup(service => service.ActivateAllMonitoringLoopsAsync(It.IsAny<CancellationToken>()))
                .ReturnsAsync(new List<MonitoringLoopState>
                {
                    new(
                        "monitor-1",
                        MonitorTypes.SETTLEMENT_ACTIVITY,
                        true,
                        DateTime.UtcNow,
                        DateTime.UtcNow.AddMinutes(1),
                        1,
                        0)
                });

            Handover
                .Setup(service => service.ExecuteHandoverAsync(It.IsAny<CancellationToken>()))
                .ReturnsAsync(new ControlHandoverResult(
                    true,
                    "handover-1",
                    "Sentinel",
                    new List<string>(),
                    new List<string>(),
                    new List<string>(),
                    DateTime.UtcNow));

            CrossValidation.Setup(service => service.OnPipelineStartAsync(It.IsAny<CancellationToken>())).Returns(Task.CompletedTask);
            CrossValidation.Setup(service => service.OnSectionStartAsync(It.IsAny<int>(), It.IsAny<string>(), It.IsAny<CancellationToken>())).Returns(Task.CompletedTask);
            CrossValidation.Setup(service => service.OnSectionCompleteAsync(
                It.IsAny<int>(),
                It.IsAny<string>(),
                It.IsAny<bool>(),
                It.IsAny<Dictionary<string, object>?>(),
                It.IsAny<CancellationToken>())).Returns(Task.CompletedTask);
            CrossValidation.Setup(service => service.OnCorridorActivationsAsync(
                It.IsAny<List<CorridorActivationResult>>(),
                It.IsAny<CancellationToken>())).Returns(Task.CompletedTask);

            // Default successful report generation
            var defaultReport = new GoLiveReport(
                ReportId: "test-report-1",
                GeneratedAt: DateTime.UtcNow,
                GlobalAutonomyState: GlobalAutonomyStates.ACTIVE,
                ConnectorsDeployed: new List<string> { "SWIFT" },
                CorridorsActivated: new List<string> { "USD-ZAR" },
                TransactionsRecovered: 100,
                LedgerRepairsExecuted: 5,
                ForceLocalPostingSucceeded: 2,
                OutstandingIncidents: new List<string>(),
                SystemValidation: new SystemValidationResult(true, DateTime.UtcNow, new Dictionary<string, ComponentHealth>(), new Dictionary<string, InfrastructureHealth>()),
                GenesisReport: new GenesisCompletionReport(
                    "genesis-1",
                    DateTime.UtcNow.AddMinutes(-5),
                    DateTime.UtcNow,
                    new Dictionary<string, decimal>(),
                    new Dictionary<string, decimal>(),
                    new Dictionary<string, decimal>(),
                    1,
                    true),
                LedgerSnapshots: new List<CanonicalLedgerView>(),
                CorridorActivations: new List<CorridorActivationResult>(),
                MonitoringLoops: new List<MonitoringLoopState>(),
                ControlHandover: new ControlHandoverResult(
                    true,
                    "handover-1",
                    "Sentinel",
                    new List<string>(),
                    new List<string>(),
                    new List<string>(),
                    DateTime.UtcNow),
                SentinelState: "ARMED_ACTIVE",
                GbccState: "ARMED_ACTIVE",
                KorsState: "ARMED_ACTIVE",
                LickSignature: "test-sig",
                AuditAnchorHash: "test-hash");

            ReportService
                .Setup(service => service.GenerateReportAsync(It.IsAny<GoLiveReportInput>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(defaultReport);

            var defaultCrossValidation = new GoLiveCrossValidationResult
            {
                ReportId = "test-report-1",
                AllValid = true,
                LickMatrix = new LickVariantMatrix(),
                UvBroadcast = new UvBroadcastSummary(),
                ServiceBusSummary = new ServiceBusGoLiveSummary(),
                GraphApiSummary = new GraphApiGoLiveSummary(),
                TotalLickSignatures = 10,
                TotalUvEvents = 5,
                TotalServiceBusMessages = 3,
                TotalGraphNotifications = 2,
                ValidatedAt = DateTime.UtcNow
            };

            CrossValidation
                .Setup(service => service.OnReportGeneratedAsync(It.IsAny<GoLiveReport>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(defaultCrossValidation);

            BankDeployment
                .Setup(service => service.DeployAllBanksAsync(It.IsAny<CancellationToken>()))
                .ReturnsAsync(new GlobalBankDeploymentResult
                {
                    TotalBanks = 2,
                    SuccessfulDeployments = 2,
                    TotalAccounts = 18,
                    TotalVaultsPaired = 10,
                    TotalCorridors = 2,
                    TotalConnectors = 2,
                    InfinityCorridorsActive = 2,
                    OmegaCorridorsActive = 2,
                    Omega777FullyActive = true
                });

            EntityMerge
                .Setup(service => service.MergeAllEntitiesAsync(It.IsAny<GlobalBankDeploymentResult>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new GlobalEntityMergeResult
                {
                    AccountsMerged = 18,
                    VaultsMerged = 10,
                    CorridorsMerged = 2,
                    ConnectorsMerged = 2,
                    UetrRailsMerged = 2,
                    UvRailsMerged = 2,
                    LedgerRailsMerged = 2,
                    Omega777Synced = true,
                    AllEntitiesSynced = true
                });

            Orchestration
                .Setup(service => service.RunAllOrchestrationsAsync(
                    It.IsAny<GlobalBankDeploymentResult>(),
                    It.IsAny<GlobalEntityMergeResult>(),
                    It.IsAny<CancellationToken>()))
                .ReturnsAsync(new OrchestrationRunResult
                {
                    TotalOrchestrations = 38,
                    VaultOrchestrations = 3,
                    AccountOrchestrations = 6,
                    LedgerOrchestrations = 3,
                    CorridorOrchestrations = 4,
                    Success = true
                });

            AuditTrail.Setup(trail => trail.LogAsync(It.IsAny<string>(), It.IsAny<object>())).Returns(Task.CompletedTask);

            Orchestrator = new GoLiveOrchestrator(
                SystemValidation.Object,
                ConnectorRegistry.Object,
                AuthorityService.Object,
                DiscoveryService.Object,
                CorrelationGraph.Object,
                GenesisRerun.Object,
                LedgerMerge.Object,
                Remediation.Object,
                Recovery.Object,
                ArtifactAutomation.Object,
                ParityValidation.Object,
                CorridorActivation.Object,
                Monitoring.Object,
                Handover.Object,
                ReportService.Object,
                CrossValidation.Object,
                BankDeployment.Object,
                EntityMerge.Object,
                Orchestration.Object,
                LickSigner.Object,
                AuditTrail.Object,
                NullLogger<GoLiveOrchestrator>.Instance);
        }
    }
}