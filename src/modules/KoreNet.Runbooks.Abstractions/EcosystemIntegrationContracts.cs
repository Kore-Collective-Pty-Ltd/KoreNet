namespace KoreNet.Runbooks.Abstractions;

/// <summary>
/// Canonical systems within the KoreNet sovereign ecosystem.
/// </summary>
public enum EcosystemSystem
{
    KoreRouter,
    KoreId,
    KoreOracle,
    KoreOrchestrator,
    KoreBridge,
    KoreChain,
    Blockchain,
    Crm,
    Settlement,
    EventBus,
    Monitoring,
    Audit,
    Passport
}

/// <summary>
/// High-level posture level for module ecosystem integration maturity.
/// </summary>
public enum IntegrationPosture
{
    Basic,
    Advanced,
    Enterprise,
    WorldExpert,
    Military,
    ApexSovereign,
    OmegaUltraInfinityPrime
}

/// <summary>
/// Validation record for module-to-ecosystem compatibility checks.
/// </summary>
public sealed record ModuleValidationRecord(
    string ModuleName,
    string CorrelationId,
    DateTime TimestampUtc,
    bool Passed,
    IReadOnlyList<EcosystemSystem> ValidatedSystems,
    IReadOnlyList<string> Findings,
    IntegrationPosture Posture);

/// <summary>
/// Monitoring signal emitted by orchestrators and module gateways.
/// </summary>
public sealed record MonitoringSignalContract(
    string SignalId,
    string CorrelationId,
    string ModuleName,
    string SignalType,
    string Severity,
    DateTime TimestampUtc,
    IReadOnlyDictionary<string, string>? Dimensions = null,
    string? Detail = null);

/// <summary>
/// Cross-integration request contract for federated module orchestration.
/// </summary>
public sealed record CrossIntegrationRequest(
    string CorrelationId,
    string SourceModule,
    IReadOnlyList<string> TargetModules,
    IReadOnlyList<EcosystemSystem> Systems,
    IntegrationPosture Posture,
    IReadOnlyDictionary<string, string>? Metadata = null);

/// <summary>
/// Cross-integration outcome contract.
/// </summary>
public sealed record CrossIntegrationResult(
    bool Success,
    string CorrelationId,
    string SourceModule,
    IReadOnlyList<string> TargetModules,
    IReadOnlyList<EcosystemSystem> Systems,
    DateTime StartedAtUtc,
    DateTime CompletedAtUtc,
    IReadOnlyList<string> AppliedActions,
    IReadOnlyList<string> Diagnostics);

/// <summary>
/// Gateway for validation, monitoring, orchestration and cross-integration against the ecosystem.
/// </summary>
public interface IEcosystemIntegrationGateway
{
    Task<ModuleValidationRecord> ValidateModuleAsync(string moduleName, RunbookInteractionContext context, CancellationToken ct = default);

    Task PublishMonitoringSignalAsync(MonitoringSignalContract signal, CancellationToken ct = default);

    Task<CrossIntegrationResult> OrchestrateCrossIntegrationAsync(CrossIntegrationRequest request, CancellationToken ct = default);

    Task<IReadOnlyDictionary<EcosystemSystem, string>> GetSystemHealthAsync(
        IReadOnlyList<EcosystemSystem> systems,
        string correlationId,
        CancellationToken ct = default);
}

/// <summary>
/// Request contract for reconciliation + remediation orchestration workflows.
/// </summary>
public sealed record ReconciliationRemediationRequest(
    string CorrelationId,
    string TenantId,
    DateTime WindowStartUtc,
    DateTime WindowEndUtc,
    bool AutoRemediate,
    IReadOnlyDictionary<string, string>? Parameters = null,
    IntegrationPosture Posture = IntegrationPosture.Enterprise);

/// <summary>
/// Result contract for reconciliation + remediation orchestration workflows.
/// </summary>
public sealed record ReconciliationRemediationResult(
    bool Success,
    string CorrelationId,
    string TenantId,
    DateTime StartedAtUtc,
    DateTime CompletedAtUtc,
    int ReconciledCount,
    int ExceptionCount,
    int RemediatedCount,
    IReadOnlyList<string> Actions,
    IReadOnlyList<string> Findings);

/// <summary>
/// Orchestrator for coordinated reconciliation and remediation operations.
/// </summary>
public interface IReconciliationRemediationOrchestrator
{
    Task<ReconciliationRemediationResult> ExecuteAsync(
        ReconciliationRemediationRequest request,
        RunbookInteractionContext? runbookContext = null,
        CancellationToken ct = default);

    Task<ModuleValidationRecord> ValidateAsync(
        string tenantId,
        string correlationId,
        CancellationToken ct = default);
}

/// <summary>
/// Request contract for an ecosystem-integrated orchestration plan spanning KoreNet modules/systems.
/// </summary>
public sealed record EcosystemOrchestrationRequest(
    string CorrelationId,
    string Initiator,
    IReadOnlyList<string> Modules,
    IReadOnlyList<EcosystemSystem> Systems,
    IntegrationPosture Posture,
    bool EnableMonitoring,
    bool EnableValidation,
    IReadOnlyDictionary<string, string>? Metadata = null);

/// <summary>
/// Result contract for ecosystem-integrated orchestration execution.
/// </summary>
public sealed record EcosystemOrchestrationResult(
    bool Success,
    string CorrelationId,
    DateTime StartedAtUtc,
    DateTime CompletedAtUtc,
    IReadOnlyList<string> Modules,
    IReadOnlyList<EcosystemSystem> Systems,
    IReadOnlyList<string> ExecutedStages,
    IReadOnlyList<string> Diagnostics);

/// <summary>
/// High-level orchestrator that coordinates module enhancement, integration,
/// cross-integration, validation, monitoring and federated orchestration.
/// </summary>
public interface IEcosystemIntegratedOrchestrator
{
    Task<EcosystemOrchestrationResult> OrchestrateAsync(
        EcosystemOrchestrationRequest request,
        RunbookInteractionContext? runbookContext = null,
        CancellationToken ct = default);

    Task<IReadOnlyList<ModuleValidationRecord>> ValidateModulesAsync(
        IReadOnlyList<string> modules,
        string correlationId,
        CancellationToken ct = default);

    Task<IReadOnlyList<MonitoringSignalContract>> GetMonitoringSignalsAsync(
        string correlationId,
        CancellationToken ct = default);
}
