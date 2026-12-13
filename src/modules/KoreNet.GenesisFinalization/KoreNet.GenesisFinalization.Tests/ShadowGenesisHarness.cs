using KoreNet.GenesisFinalization.Application.Executors;
using KoreNet.GenesisFinalization.Application.Services;
using KoreNet.GenesisFinalization.Core.Interfaces;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;

namespace KoreNet.GenesisFinalization.Tests;

/// <summary>
/// Wires the real GenesisOrchestrator, all 18 real section executors and the
/// real GenesisReportGenerator against in-memory stores. This is the shadow
/// execution path for gap G-P1-008: it runs the identical code the
/// ledger-truth host runs, minus the SQL Server persistence.
/// </summary>
internal sealed class ShadowGenesisHarness
{
    private static ILogger<T> Log<T>() => NullLogger<T>.Instance;

    public ShadowStore.RunRepo Runs { get; } = new();
    public ShadowStore.SectionResultRepo SectionResults { get; } = new();
    public ShadowStore.InstitutionRepo Institutions { get; } = new();
    public ShadowStore.SignatoryRepo Signatories { get; } = new();
    public ShadowStore.AccountRepo Accounts { get; } = new();
    public ShadowStore.TreasuryRepo Treasuries { get; } = new();
    public ShadowStore.VaultRepo Vaults { get; } = new();
    public ShadowStore.CorridorRepo Corridors { get; } = new();
    public ShadowStore.ToggleRepo Toggles { get; } = new();
    public ShadowStore.HydrationRepo Hydrations { get; } = new();
    public ShadowStore.LiquidityRouteRepo LiquidityRoutes { get; } = new();
    public ShadowStore.MergeJobRepo MergeJobs { get; } = new();
    public ShadowStore.SyncEventRepo SyncEvents { get; } = new();
    public ShadowStore.TopologyRepo Topology { get; } = new();
    public ShadowStore.RemediationRepo Remediations { get; } = new();
    public ShadowStore.AuditRepo Audit { get; } = new();
    public ShadowStore.ReportRepo Reports { get; } = new();

    public GenesisOrchestrator Orchestrator { get; }

    public ShadowGenesisHarness(IGenesisLedgerEvidence evidence)
    {
        var reportGenerator = new GenesisReportGenerator(
            Institutions, Signatories, Accounts, Treasuries, Vaults, Corridors,
            Toggles, MergeJobs, SyncEvents, Reports, Log<GenesisReportGenerator>());

        var executors = new ISectionExecutor[]
        {
            new S01_InstitutionRegistrationExecutor(Institutions, Audit, new EmptyBankProfileRegistry(), Log<S01_InstitutionRegistrationExecutor>()),
            new S02_SignatoryAuthorityExecutor(Signatories, Audit, Log<S02_SignatoryAuthorityExecutor>()),
            new S03_AccountStructureExecutor(Accounts, Audit, Log<S03_AccountStructureExecutor>()),
            new S04_TreasuryStructureExecutor(Treasuries, Audit, Log<S04_TreasuryStructureExecutor>()),
            new S05_VaultTopologyExecutor(Vaults, Audit, Log<S05_VaultTopologyExecutor>()),
            new S06_CorrespondentCorridorExecutor(Corridors, Audit, Log<S06_CorrespondentCorridorExecutor>()),
            new S07_ToggleControlExecutor(Toggles, Audit, Log<S07_ToggleControlExecutor>()),
            new S08_VaultHydrationExecutor(Hydrations, Vaults, Audit, Log<S08_VaultHydrationExecutor>()),
            new S09_TreasuryLiquidityRoutingExecutor(LiquidityRoutes, Audit, Log<S09_TreasuryLiquidityRoutingExecutor>()),
            new S10_CorridorActivationExecutor(Corridors, Audit, Log<S10_CorridorActivationExecutor>()),
            new S11_GlobalVaultTopologyUpdateExecutor(Topology, Audit, Log<S11_GlobalVaultTopologyUpdateExecutor>()),
            new S12_PaymentRemediationExecutor(Remediations, Audit, Log<S12_PaymentRemediationExecutor>()),
            new S13_LedgerReconciliationExecutor(MergeJobs, Audit, evidence, Log<S13_LedgerReconciliationExecutor>()),
            new S14_GlobalLedgerMergeExecutor(MergeJobs, Audit, evidence, Log<S14_GlobalLedgerMergeExecutor>()),
            new S15_PermanentLedgerSyncExecutor(SyncEvents, Audit, evidence, Log<S15_PermanentLedgerSyncExecutor>()),
            new S16_TopologyGraphUpdateExecutor(Topology, Audit, Log<S16_TopologyGraphUpdateExecutor>()),
            new S17_ReadinessValidationExecutor(Institutions, Signatories, Accounts, Treasuries,
                Vaults, Corridors, Toggles, MergeJobs, SyncEvents, Audit, Log<S17_ReadinessValidationExecutor>()),
            new S18_FinalReportExecutor(reportGenerator, Audit, Log<S18_FinalReportExecutor>()),
        };

        Orchestrator = new GenesisOrchestrator(
            executors, Runs, SectionResults, Audit, Log<GenesisOrchestrator>());
    }
}
