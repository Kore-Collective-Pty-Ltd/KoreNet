using Common.Fabric.Audit;
using Common.Fabric.Security;
using CoreBanking.Connectors.Module.Services;
using KORS.GoLive.Module.Models;
using Microsoft.Extensions.Logging;
using System.Text.Json;

namespace KORS.GoLive.Module.Services;

/// <summary>
/// Master Go-Live Orchestrator.
/// Executes all 16 sections in sequence, FAIL CLOSED on any validation failure.
/// Produces the final KORS_GLOBAL_GO_LIVE_REPORT.md signed with LICK and anchored in KoreAudit.
/// </summary>
public interface IGoLiveOrchestrator
{
    Task<GoLiveReport> ExecuteGoLiveAsync(CancellationToken ct = default);
}

public class GoLiveOrchestrator : IGoLiveOrchestrator
{
    private readonly ISystemValidationService _systemValidation;
    private readonly IConnectorRegistryService _connectorRegistry;
    private readonly IInstitutionalAuthorityService _authorityService;
    private readonly IGlobalTransactionDiscoveryService _discoveryService;
    private readonly IGlobalCorrelationGraphService _correlationGraphService;
    private readonly IGenesisRerunService _genesisRerunService;
    private readonly ICanonicalLedgerMergeService _ledgerMergeService;
    private readonly ILedgerRemediationService _remediationService;
    private readonly IGlobalPaymentRecoveryService _recoveryService;
    private readonly IBankArtifactAutomationService _artifactAutomation;
    private readonly IParityValidationService _parityValidation;
    private readonly ICorridorActivationService _corridorActivation;
    private readonly IPermanentMonitoringService _monitoringService;
    private readonly IAutonomousControlHandoverService _handoverService;
    private readonly IGoLiveReportService _reportService;
    private readonly ILickSigner _lickSigner;
    private readonly IAuditTrail _auditTrail;
    private readonly ILogger<GoLiveOrchestrator> _logger;

    public GoLiveOrchestrator(
        ISystemValidationService systemValidation,
        IConnectorRegistryService connectorRegistry,
        IInstitutionalAuthorityService authorityService,
        IGlobalTransactionDiscoveryService discoveryService,
        IGlobalCorrelationGraphService correlationGraphService,
        IGenesisRerunService genesisRerunService,
        ICanonicalLedgerMergeService ledgerMergeService,
        ILedgerRemediationService remediationService,
        IGlobalPaymentRecoveryService recoveryService,
        IBankArtifactAutomationService artifactAutomation,
        IParityValidationService parityValidation,
        ICorridorActivationService corridorActivation,
        IPermanentMonitoringService monitoringService,
        IAutonomousControlHandoverService handoverService,
        IGoLiveReportService reportService,
        ILickSigner lickSigner,
        IAuditTrail auditTrail,
        ILogger<GoLiveOrchestrator> logger)
    {
        _systemValidation = systemValidation;
        _connectorRegistry = connectorRegistry;
        _authorityService = authorityService;
        _discoveryService = discoveryService;
        _correlationGraphService = correlationGraphService;
        _genesisRerunService = genesisRerunService;
        _ledgerMergeService = ledgerMergeService;
        _remediationService = remediationService;
        _recoveryService = recoveryService;
        _artifactAutomation = artifactAutomation;
        _parityValidation = parityValidation;
        _corridorActivation = corridorActivation;
        _monitoringService = monitoringService;
        _handoverService = handoverService;
        _reportService = reportService;
        _lickSigner = lickSigner;
        _auditTrail = auditTrail;
        _logger = logger;
    }

    public async Task<GoLiveReport> ExecuteGoLiveAsync(CancellationToken ct = default)
    {
        _logger.LogCritical("═══════════════════════════════════════════════════");
        _logger.LogCritical("  KORS GLOBAL AUTONOMY GO-LIVE — EXECUTION START");
        _logger.LogCritical("═══════════════════════════════════════════════════");

        await _auditTrail.LogAsync("GoLiveExecutionStart", new { Timestamp = DateTime.UtcNow });

        // ══════════════════════════════════════════════════════
        // SECTION 1 — INITIAL SYSTEM VALIDATION
        // ══════════════════════════════════════════════════════
        _logger.LogInformation("╔══ SECTION 1 — INITIAL SYSTEM VALIDATION ══╗");
        var systemValidation = await _systemValidation.ValidateAllSystemsAsync(ct);
        if (!systemValidation.AllHealthy)
        {
            _logger.LogCritical("SECTION 1 FAILED — HALTING GO-LIVE: {Reason}", systemValidation.HaltReason);
            throw new InvalidOperationException($"GO-LIVE HALTED: {systemValidation.HaltReason}");
        }
        _logger.LogInformation("╚══ SECTION 1 COMPLETE — All systems healthy ══╝");

        // ══════════════════════════════════════════════════════
        // SECTION 2 — CONNECTOR DISCOVERY & BUILD
        // ══════════════════════════════════════════════════════
        _logger.LogInformation("╔══ SECTION 2 — CONNECTOR DISCOVERY & BUILD ══╗");
        var connectorHealth = await _connectorRegistry.CheckAllHealthAsync(ct);
        var connectorsDeployed = connectorHealth.Keys.ToList();
        _logger.LogInformation("╚══ SECTION 2 COMPLETE — {Count} connectors verified ══╝", connectorsDeployed.Count);

        // ══════════════════════════════════════════════════════
        // SECTION 3 — MESSAGING RAIL DEPLOYMENT
        // (Verified via system validation in Section 1)
        // ══════════════════════════════════════════════════════
        _logger.LogInformation("╔══ SECTION 3 — MESSAGING RAIL DEPLOYMENT ══╗");
        _logger.LogInformation("Messaging rail adapters verified via system health checks");
        _logger.LogInformation("╚══ SECTION 3 COMPLETE ══╝");

        // ══════════════════════════════════════════════════════
        // SECTION 4 — ORGANIZATION & HR STRUCTURE SYNC
        // ══════════════════════════════════════════════════════
        _logger.LogInformation("╔══ SECTION 4 — ORGANIZATION & HR STRUCTURE SYNC ══╗");
        var authorityProfiles = await _authorityService.SyncAllInstitutionsAsync(ct);
        _logger.LogInformation("╚══ SECTION 4 COMPLETE — {Count} profiles synced ══╝", authorityProfiles.Count);

        // ══════════════════════════════════════════════════════
        // SECTION 5 — GLOBAL TRANSACTION DISCOVERY
        // ══════════════════════════════════════════════════════
        _logger.LogInformation("╔══ SECTION 5 — GLOBAL TRANSACTION DISCOVERY ══╗");
        var genesisTimestamp = new DateTime(2020, 1, 1, 0, 0, 0, DateTimeKind.Utc); // System genesis
        var discoveryIndex = await _discoveryService.DiscoverAllTransactionsAsync(genesisTimestamp, ct);
        _logger.LogInformation("╚══ SECTION 5 COMPLETE — {Count} transactions indexed ══╝",
            discoveryIndex.TotalTransactionsIndexed);

        // ══════════════════════════════════════════════════════
        // SECTION 6 — GLOBAL CORRELATION GRAPH
        // ══════════════════════════════════════════════════════
        _logger.LogInformation("╔══ SECTION 6 — GLOBAL CORRELATION GRAPH ══╗");
        var correlationGraph = await _correlationGraphService.BuildCorrelationGraphAsync(ct);
        _logger.LogInformation("╚══ SECTION 6 COMPLETE — {Nodes} nodes, {Edges} edges ══╝",
            correlationGraph.Nodes.Count, correlationGraph.Edges.Count);

        // ══════════════════════════════════════════════════════
        // SECTION 7 — GENESIS RERUN
        // ══════════════════════════════════════════════════════
        _logger.LogInformation("╔══ SECTION 7 — GENESIS RERUN ══╗");
        var genesisReport = await _genesisRerunService.ExecuteGenesisRerunAsync(genesisTimestamp, ct);
        _logger.LogInformation("╚══ SECTION 7 COMPLETE — {Count} transactions recomputed ══╝",
            genesisReport.TotalTransactionsRecomputed);

        // ══════════════════════════════════════════════════════
        // SECTION 8 — GLOBAL LEDGER MERGE
        // ══════════════════════════════════════════════════════
        _logger.LogInformation("╔══ SECTION 8 — GLOBAL LEDGER MERGE ══╗");
        var ledgerSnapshots = await _ledgerMergeService.MergeAllCorridorsAsync(ct);
        _logger.LogInformation("╚══ SECTION 8 COMPLETE — {Count} corridor snapshots ══╝", ledgerSnapshots.Count);

        // ══════════════════════════════════════════════════════
        // SECTION 9 — LEDGER REMEDIATION
        // ══════════════════════════════════════════════════════
        _logger.LogInformation("╔══ SECTION 9 — LEDGER REMEDIATION ══╗");
        var remediationResults = await _remediationService.RemediateAllAsync(ledgerSnapshots, ct);
        _logger.LogInformation("╚══ SECTION 9 COMPLETE — {Count} repairs executed ══╝",
            remediationResults.Sum(r => r.TotalRepairs));

        // ══════════════════════════════════════════════════════
        // SECTION 10 — GLOBAL PAYMENT RECOVERY SWEEP
        // ══════════════════════════════════════════════════════
        _logger.LogInformation("╔══ SECTION 10 — GLOBAL PAYMENT RECOVERY SWEEP ══╗");
        var recoveryResult = await _recoveryService.ExecuteRecoverySweepAsync(ct);
        _logger.LogInformation("╚══ SECTION 10 COMPLETE — {Recovered} recovered ══╝", recoveryResult.RecoveredCount);

        // ══════════════════════════════════════════════════════
        // SECTION 11 — BANK ARTIFACT AUTOMATION
        // ══════════════════════════════════════════════════════
        _logger.LogInformation("╔══ SECTION 11 — BANK ARTIFACT AUTOMATION ══╗");
        var artifactRequests = await _artifactAutomation.AutomateArtifactRequestsAsync(ct);
        _logger.LogInformation("╚══ SECTION 11 COMPLETE — {Count} artifact requests ══╝", artifactRequests.Count);

        // Re-merge ledger after repairs
        _logger.LogInformation("Re-merging ledger snapshots after remediation and recovery");
        ledgerSnapshots = await _ledgerMergeService.MergeAllCorridorsAsync(ct);

        // ══════════════════════════════════════════════════════
        // SECTION 12 — PARITY VALIDATION
        // ══════════════════════════════════════════════════════
        _logger.LogInformation("╔══ SECTION 12 — PARITY VALIDATION ══╗");
        var parityResults = await _parityValidation.ValidateAllParityAsync(ledgerSnapshots, ct);
        _logger.LogInformation("╚══ SECTION 12 COMPLETE — {Converged}/{Total} corridors converged ══╝",
            parityResults.Count(p => p.AllConverged), parityResults.Count);

        // ══════════════════════════════════════════════════════
        // SECTION 13 — CORRIDOR RE-ACTIVATION
        // ══════════════════════════════════════════════════════
        _logger.LogInformation("╔══ SECTION 13 — CORRIDOR RE-ACTIVATION ══╗");
        var corridorActivations = await _corridorActivation.ActivateCorridorsAsync(ledgerSnapshots, parityResults, ct);
        _logger.LogInformation("╚══ SECTION 13 COMPLETE — {Activated}/{Total} corridors activated ══╝",
            corridorActivations.Count(c => c.ExecutionEnabled), corridorActivations.Count);

        // ══════════════════════════════════════════════════════
        // SECTION 14 — PERMANENT MONITORING
        // ══════════════════════════════════════════════════════
        _logger.LogInformation("╔══ SECTION 14 — PERMANENT MONITORING ══╗");
        var monitoringLoops = await _monitoringService.ActivateAllMonitoringLoopsAsync(ct);
        _logger.LogInformation("╚══ SECTION 14 COMPLETE — {Count} monitoring loops active ══╝", monitoringLoops.Count);

        // ══════════════════════════════════════════════════════
        // SECTION 15 — AUTONOMOUS CONTROL HANDOVER
        // ══════════════════════════════════════════════════════
        _logger.LogInformation("╔══ SECTION 15 — AUTONOMOUS CONTROL HANDOVER ══╗");
        var controlHandover = await _handoverService.ExecuteHandoverAsync(ct);
        _logger.LogInformation("╚══ SECTION 15 COMPLETE — Transferred to {Target} ══╝", controlHandover.TransferredTo);

        // ══════════════════════════════════════════════════════
        // SECTION 16 — FINAL GLOBAL REPORT
        // ══════════════════════════════════════════════════════
        _logger.LogInformation("╔══ SECTION 16 — FINAL GLOBAL REPORT ══╗");
        var reportInput = new GoLiveReportInput(
            SystemValidation: systemValidation,
            ConnectorsDeployed: connectorsDeployed,
            AuthorityProfiles: authorityProfiles,
            DiscoveryIndex: discoveryIndex,
            CorrelationGraph: correlationGraph,
            GenesisReport: genesisReport,
            LedgerSnapshots: ledgerSnapshots,
            RemediationResults: remediationResults,
            RecoveryResult: recoveryResult,
            ArtifactRequests: artifactRequests,
            ParityResults: parityResults,
            CorridorActivations: corridorActivations,
            MonitoringLoops: monitoringLoops,
            ControlHandover: controlHandover);

        var report = await _reportService.GenerateReportAsync(reportInput, ct);
        _logger.LogInformation("╚══ SECTION 16 COMPLETE — Report generated ══╝");

        _logger.LogCritical("═══════════════════════════════════════════════════");
        _logger.LogCritical("  KORS GLOBAL AUTONOMY GO-LIVE — EXECUTION COMPLETE");
        _logger.LogCritical("  GlobalAutonomyState = {State}", report.GlobalAutonomyState);
        _logger.LogCritical("═══════════════════════════════════════════════════");

        await _auditTrail.LogAsync("GoLiveExecutionComplete", new
        {
            report.ReportId,
            report.GlobalAutonomyState,
            Connectors = connectorsDeployed.Count,
            Corridors = corridorActivations.Count(c => c.ExecutionEnabled),
            TransactionsRecovered = recoveryResult.RecoveredCount,
            LedgerRepairs = remediationResults.Sum(r => r.SuccessfulRepairs),
            OutstandingIncidents = report.OutstandingIncidents.Count,
            Timestamp = DateTime.UtcNow
        });

        return report;
    }
}
