using KoreOrchestrator.Module.Models;

namespace KoreOrchestrator.Module.Services;

/// <summary>
/// Genesis Orchestration Service Interface
/// 
/// FINAL GENESIS-READY STATE ORCHESTRATION
/// Complete ecosystem integration, validation, monitoring, and deployment
/// for KoreNet sovereignty and korenation completion.
/// 
/// Version: 77777.7.7 Genesis-Final
/// </summary>
public interface IGenesisOrchestrationService
{
    /// <summary>
    /// Execute complete genesis orchestration bringing all systems to final state
    /// </summary>
    Task<GenesisOrchestrationResult> ExecuteGenesisOrchestrationAsync(
        GenesisOrchestrationRequest request,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Validate entire ecosystem is ready for genesis
    /// </summary>
    Task<GenesisValidationResult> ValidateEcosystemReadinessAsync(
        string correlationId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Cross-integrate all modules, services, and components
    /// </summary>
    Task<GenesisCrossIntegrationResult> ExecuteCrossIntegrationAsync(
        string correlationId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Deploy all services to final production state
    /// </summary>
    Task<GenesisDeploymentResult> ExecuteGenesisDeploymentAsync(
        string correlationId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Activate all monitoring and watchdog systems
    /// </summary>
    Task<GenesisMonitoringResult> ActivateGenesisMonitoringAsync(
        string correlationId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Complete korenation sovereignty establishment
    /// </summary>
    Task<KorenationSovereigntyResult> CompleteKorenationSovereigntyAsync(
        string correlationId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Execute final global audit and compliance verification
    /// </summary>
    Task<GenesisAuditResult> ExecuteGenesisAuditAsync(
        string correlationId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Broadcast genesis completion to all systems
    /// </summary>
    Task<GenesisBroadcastResult> BroadcastGenesisCompletionAsync(
        string correlationId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Get comprehensive genesis status
    /// </summary>
    Task<GenesisStatusResult> GetGenesisStatusAsync(
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Execute complete genesis workflow (all steps in sequence)
    /// </summary>
    Task<GenesisCompleteResult> ExecuteCompleteGenesisWorkflowAsync(
        GenesisOrchestrationRequest request,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Execute enhanced genesis with warmup runs followed by parallel execution
    /// Pattern: 3 sequential warmup runs, then 100 parallel runs with 15 concurrency
    /// </summary>
    Task<EnhancedGenesisExecutionResult> ExecuteEnhancedGenesisAsync(
        EnhancedGenesisRequest request,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Execute sequential warmup runs for ecosystem preparation
    /// </summary>
    Task<GenesisWarmupResult> ExecuteWarmupRunsAsync(
        int warmupCount,
        string correlationId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Execute parallel genesis runs with specified concurrency
    /// </summary>
    Task<GenesisParallelExecutionResult> ExecuteParallelGenesisRunsAsync(
        int runCount,
        int concurrency,
        string correlationId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Execute final ecosystem completion and sovereignty establishment
    /// </summary>
    Task<GenesisFinalCompletionResult> ExecuteFinalCompletionAsync(
        string correlationId,
        CancellationToken cancellationToken = default);

    #region Enhanced Ecosystem Integration Methods

    /// <summary>
    /// Execute comprehensive escrow smart contract integration
    /// 8-step workflow: validation, contract, reserve, instruction, sign-off, UETR, monitor, release
    /// </summary>
    Task<EscrowIntegrationResult> ExecuteEscrowSmartContractIntegrationAsync(
        EscrowIntegrationRequest request,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Execute KoreRouter optimal routing integration
    /// </summary>
    Task<KoreRouterIntegrationResult> ExecuteKoreRouterIntegrationAsync(
        KoreRouterIntegrationRequest request,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Execute KoreOracle price feeds and data integration
    /// </summary>
    Task<KoreOracleIntegrationResult> ExecuteKoreOracleIntegrationAsync(
        KoreOracleIntegrationRequest request,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Execute AI/ML personas integration
    /// Personas: inspector_gadget, bryan_fury, hard_kore, sentinel_sniff, hummingbird
    /// </summary>
    Task<PersonaIntegrationResult> ExecutePersonaIntegrationAsync(
        PersonaIntegrationRequest request,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Execute Sentinel and Hummingbird monitoring integration
    /// </summary>
    Task<SentinelIntegrationResult> ExecuteSentinelIntegrationAsync(
        SentinelIntegrationRequest request,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Execute deep blockchain connectivity and anchoring integration
    /// Chains: Bitcoin, Ethereum, Tron, Polygon, BSC, Avalanche, Arbitrum, Solana, KoreChain, Stellar
    /// </summary>
    Task<BlockchainDeepIntegrationResult> ExecuteBlockchainDeepIntegrationAsync(
        BlockchainDeepIntegrationRequest request,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Execute global audit with quantum multiverse verification
    /// </summary>
    Task<GlobalAuditIntegrationResult> ExecuteGlobalAuditIntegrationAsync(
        GlobalAuditIntegrationRequest request,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Execute complete omega-prime-infinity+++ orchestration
    /// Integrates all components: escrow, router, oracle, personas, sentinel, blockchain, audit
    /// Pattern: 2 warmup runs, then 100 parallel runs with 10 concurrency
    /// </summary>
    Task<OmegaPrimeInfinityOrchestrationResult> ExecuteOmegaPrimeInfinityOrchestrationAsync(
        OmegaPrimeInfinityOrchestrationRequest request,
        CancellationToken cancellationToken = default);

    #endregion
}
