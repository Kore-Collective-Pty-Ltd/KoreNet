using KoreOrchestrator.Module.Models;

namespace KoreOrchestrator.Module.Services;

/// <summary>
/// Omega-Omega-Prime-Infinity+++ Cross-Integration Orchestration Service Interface
/// 
/// FINAL OMEGA-OMEGA-PRIME-INFINITY+++ CINEMATIC THEATRICAL OMNIVISION PASSPORT
/// SYMBOLIC UNIVERSAL OMNIVERSAL KOREHQ ONEKORE KORENATION QUEST KOREID KORELEDGER
/// ULL UBL UAL UFG KOREISO CELESTIAL SOVEREIGN QUANTUM PRIMEVAL GRANDMASTER
/// WORLD EXPERT MILITARY OMEGA ULTRA PRIME INFINITY+++ IMAX TOTALITY
/// 
/// This service orchestrates comprehensive cross-integration with every part, module,
/// service, workload, interface, portal, dashboard, hub, website, and cronjob of the
/// entire KoreNet ecosystem.
/// </summary>
public interface IOmegaOmegaPrimeInfinityOrchestrationService
{
    /// <summary>
    /// Execute complete ecosystem cross-integration orchestration
    /// </summary>
    Task<OmegaOrchestrationResponse> ExecuteOmegaOrchestrationAsync(
        OmegaOrchestrationRequest request, 
        CancellationToken ct = default);

    /// <summary>
    /// Execute sequential warmup runs (2 runs)
    /// </summary>
    Task<List<OmegaRunResult>> ExecuteSequentialWarmupRunsAsync(
        OmegaOrchestrationRequest request,
        int runCount = 2,
        CancellationToken ct = default);

    /// <summary>
    /// Execute parallel runs with specified concurrency (100 runs, 10 concurrency)
    /// </summary>
    Task<List<OmegaRunResult>> ExecuteParallelRunsAsync(
        OmegaOrchestrationRequest request,
        int totalRuns = 100,
        int concurrency = 10,
        CancellationToken ct = default);

    /// <summary>
    /// Execute complete orchestration pattern: 2 sequential + 100 parallel (10 concurrency)
    /// </summary>
    Task<OmegaCompleteOrchestrationResult> ExecuteCompleteOrchestrationPatternAsync(
        OmegaOrchestrationRequest request,
        CancellationToken ct = default);

    /// <summary>
    /// Integrate with all KoreNet modules
    /// </summary>
    Task<ModuleIntegrationResult> IntegrateAllModulesAsync(
        string correlationId,
        CancellationToken ct = default);

    /// <summary>
    /// Integrate with all blockchain services
    /// </summary>
    Task<BlockchainIntegrationResult> IntegrateBlockchainServicesAsync(
        string correlationId,
        CancellationToken ct = default);

    /// <summary>
    /// Integrate with all AI/ML services
    /// </summary>
    Task<AIMLIntegrationResult> IntegrateAIMLServicesAsync(
        string correlationId,
        CancellationToken ct = default);

    /// <summary>
    /// Integrate with all personas
    /// </summary>
    Task<PersonaIntegrationResult> IntegratePersonasAsync(
        string correlationId,
        CancellationToken ct = default);

    /// <summary>
    /// Integrate with all portals, dashboards, and hubs
    /// </summary>
    Task<PortalIntegrationResult> IntegratePortalsAndDashboardsAsync(
        string correlationId,
        CancellationToken ct = default);

    /// <summary>
    /// Integrate with all cronjobs and scheduled tasks
    /// </summary>
    Task<CronjobIntegrationResult> IntegrateCronjobsAsync(
        string correlationId,
        CancellationToken ct = default);

    /// <summary>
    /// Execute ULL broadcast to all systems
    /// </summary>
    Task<ULLBroadcastResult> BroadcastToAllSystemsAsync(
        string correlationId,
        string eventType,
        Dictionary<string, object> eventData,
        CancellationToken ct = default);

    /// <summary>
    /// Get comprehensive ecosystem health status
    /// </summary>
    Task<EcosystemHealthResult> GetEcosystemHealthAsync(
        CancellationToken ct = default);

    /// <summary>
    /// Execute quantum-secured cross-integration
    /// </summary>
    Task<QuantumIntegrationResult> ExecuteQuantumSecuredIntegrationAsync(
        string correlationId,
        CancellationToken ct = default);

    /// <summary>
    /// Execute sentinel monitoring integration
    /// </summary>
    Task<SentinelIntegrationResult> ExecuteSentinelIntegrationAsync(
        string correlationId,
        CancellationToken ct = default);

    /// <summary>
    /// Execute escrow smart contract integration
    /// </summary>
    Task<EscrowSmartContractResult> ExecuteEscrowSmartContractIntegrationAsync(
        string correlationId,
        CancellationToken ct = default);

    /// <summary>
    /// Execute global audit quantum multiversal integration
    /// </summary>
    Task<GlobalAuditResult> ExecuteGlobalAuditIntegrationAsync(
        string correlationId,
        CancellationToken ct = default);
}
