namespace KoreOrchestrator.Module.Models;

/// <summary>
/// Genesis Orchestration Models
/// 
/// FINAL GENESIS-READY STATE MODELS
/// Complete ecosystem integration, validation, monitoring, and deployment
/// for KoreNet sovereignty and korenation completion.
/// 
/// Version: 7.7.7 Genesis-Final
/// </summary>

#region Request Models

public class GenesisOrchestrationRequest
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string KoreId { get; set; } = $"KORE-GENESIS-{DateTime.UtcNow:yyyyMMddHHmmss}";
    public string Tier { get; set; } = "Genesis-Final-Omega-Prime-Infinity+++";
    public DateTime RequestedAt { get; set; } = DateTime.UtcNow;
    public string RequestedBy { get; set; } = "KoreNet-Genesis-Orchestrator";
    
    public GenesisConfiguration Configuration { get; set; } = new();
    public GenesisValidationOptions ValidationOptions { get; set; } = new();
    public GenesisDeploymentOptions DeploymentOptions { get; set; } = new();
    public GenesisMonitoringOptions MonitoringOptions { get; set; } = new();
}

public class GenesisConfiguration
{
    public bool EnableFullIntegration { get; set; } = true;
    public bool EnableCrossValidation { get; set; } = true;
    public bool EnableMonitoring { get; set; } = true;
    public bool EnableDeployment { get; set; } = true;
    public bool EnableSovereignty { get; set; } = true;
    public bool EnableAudit { get; set; } = true;
    public bool EnableBroadcast { get; set; } = true;
    public int ParallelConcurrency { get; set; } = 10;
    public string Environment { get; set; } = "Production";
    public string Version { get; set; } = "7.7.7";
}

public class GenesisValidationOptions
{
    public bool ValidateModules { get; set; } = true;
    public bool ValidateBlockchains { get; set; } = true;
    public bool ValidateAIML { get; set; } = true;
    public bool ValidatePersonas { get; set; } = true;
    public bool ValidatePortals { get; set; } = true;
    public bool ValidateCronjobs { get; set; } = true;
    public bool ValidateInfrastructure { get; set; } = true;
    public bool ValidateCompliance { get; set; } = true;
    public bool ValidateSecurity { get; set; } = true;
}

public class GenesisDeploymentOptions
{
    public bool DeployToProduction { get; set; } = true;
    public bool EnableParallelDeployment { get; set; } = true;
    public int DeploymentConcurrency { get; set; } = 10;
    public bool EnableRollback { get; set; } = true;
    public bool EnableHealthChecks { get; set; } = true;
    public string TargetCluster { get; set; } = "akskoreneet";
    public string TargetNamespace { get; set; } = "korenet";
    public string ContainerRegistry { get; set; } = "korenetsacr.azurecr.io";
}

public class GenesisMonitoringOptions
{
    public bool EnableSentinel { get; set; } = true;
    public bool EnableWatchdog { get; set; } = true;
    public bool EnableKorePulse { get; set; } = true;
    public bool EnableKoreDoctor { get; set; } = true;
    public bool EnableOmniView { get; set; } = true;
    public bool EnableAlerts { get; set; } = true;
    public bool EnableMetrics { get; set; } = true;
    public bool EnableTracing { get; set; } = true;
}

#endregion

#region Result Models

public class GenesisOrchestrationResult
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string CorrelationId { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string Status { get; set; } = "Pending";
    public DateTime StartedAt { get; set; }
    public DateTime CompletedAt { get; set; }
    public TimeSpan Duration => CompletedAt - StartedAt;
    
    public GenesisValidationResult? ValidationResult { get; set; }
    public GenesisCrossIntegrationResult? CrossIntegrationResult { get; set; }
    public GenesisDeploymentResult? DeploymentResult { get; set; }
    public GenesisMonitoringResult? MonitoringResult { get; set; }
    public KorenationSovereigntyResult? SovereigntyResult { get; set; }
    public GenesisAuditResult? AuditResult { get; set; }
    public GenesisBroadcastResult? BroadcastResult { get; set; }
    
    public List<string> Messages { get; set; } = new();
    public List<string> Warnings { get; set; } = new();
    public List<string> Errors { get; set; } = new();
}

public class GenesisValidationResult
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string CorrelationId { get; set; } = string.Empty;
    public bool IsValid { get; set; }
    public string Status { get; set; } = "Pending";
    public DateTime ValidatedAt { get; set; } = DateTime.UtcNow;
    
    public int TotalModulesValidated { get; set; }
    public int ModulesReady { get; set; }
    public int ModulesNotReady { get; set; }
    
    public List<ModuleValidationStatus> ModuleStatuses { get; set; } = new();
    public List<BlockchainValidationStatus> BlockchainStatuses { get; set; } = new();
    public List<ServiceValidationStatus> ServiceStatuses { get; set; } = new();
    public List<InfrastructureValidationStatus> InfrastructureStatuses { get; set; } = new();
    
    public List<string> ValidationMessages { get; set; } = new();
    public List<string> ValidationWarnings { get; set; } = new();
    public List<string> ValidationErrors { get; set; } = new();
}

public class ModuleValidationStatus
{
    public string ModuleName { get; set; } = string.Empty;
    public string Category { get; set; } = string.Empty;
    public bool IsReady { get; set; }
    public string Status { get; set; } = "Unknown";
    public string Endpoint { get; set; } = string.Empty;
    public bool HealthCheckPassed { get; set; }
    public DateTime LastChecked { get; set; } = DateTime.UtcNow;
    public List<string> Features { get; set; } = new();
    public Dictionary<string, object> Metadata { get; set; } = new();
}

public class BlockchainValidationStatus
{
    public string ChainName { get; set; } = string.Empty;
    public string ChainId { get; set; } = string.Empty;
    public bool IsConnected { get; set; }
    public bool BridgeActive { get; set; }
    public string Status { get; set; } = "Unknown";
    public long LatestBlock { get; set; }
    public DateTime LastSynced { get; set; } = DateTime.UtcNow;
    public Dictionary<string, object> Metadata { get; set; } = new();
}

public class ServiceValidationStatus
{
    public string ServiceName { get; set; } = string.Empty;
    public string ServiceType { get; set; } = string.Empty;
    public bool IsHealthy { get; set; }
    public string Status { get; set; } = "Unknown";
    public string Endpoint { get; set; } = string.Empty;
    public DateTime LastHealthCheck { get; set; } = DateTime.UtcNow;
    public Dictionary<string, object> Metadata { get; set; } = new();
}

public class InfrastructureValidationStatus
{
    public string ComponentName { get; set; } = string.Empty;
    public string ComponentType { get; set; } = string.Empty;
    public bool IsOperational { get; set; }
    public string Status { get; set; } = "Unknown";
    public Dictionary<string, object> Metadata { get; set; } = new();
}

public class GenesisCrossIntegrationResult
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string CorrelationId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string Status { get; set; } = "Pending";
    public DateTime IntegratedAt { get; set; } = DateTime.UtcNow;
    
    public int TotalIntegrations { get; set; }
    public int SuccessfulIntegrations { get; set; }
    public int FailedIntegrations { get; set; }
    
    public List<IntegrationLink> IntegrationLinks { get; set; } = new();
    public List<string> IntegrationMessages { get; set; } = new();
    public List<string> IntegrationErrors { get; set; } = new();
}

public class IntegrationLink
{
    public string SourceModule { get; set; } = string.Empty;
    public string TargetModule { get; set; } = string.Empty;
    public string IntegrationType { get; set; } = string.Empty;
    public bool IsActive { get; set; }
    public string Status { get; set; } = "Unknown";
    public DateTime EstablishedAt { get; set; } = DateTime.UtcNow;
    public Dictionary<string, object> Metadata { get; set; } = new();
}

public class GenesisDeploymentResult
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string CorrelationId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string Status { get; set; } = "Pending";
    public DateTime DeployedAt { get; set; } = DateTime.UtcNow;
    
    public string TargetCluster { get; set; } = string.Empty;
    public string TargetNamespace { get; set; } = string.Empty;
    public string HelmRelease { get; set; } = string.Empty;
    public string Version { get; set; } = "7.7.7";
    
    public int TotalServices { get; set; }
    public int DeployedServices { get; set; }
    public int FailedServices { get; set; }
    
    public List<ServiceDeploymentStatus> ServiceDeployments { get; set; } = new();
    public List<string> DeploymentMessages { get; set; } = new();
    public List<string> DeploymentErrors { get; set; } = new();
}

public class ServiceDeploymentStatus
{
    public string ServiceName { get; set; } = string.Empty;
    public string ImageTag { get; set; } = "7.7.7";
    public bool IsDeployed { get; set; }
    public string Status { get; set; } = "Unknown";
    public int Replicas { get; set; }
    public int ReadyReplicas { get; set; }
    public DateTime DeployedAt { get; set; } = DateTime.UtcNow;
    public Dictionary<string, object> Metadata { get; set; } = new();
}

public class GenesisMonitoringResult
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string CorrelationId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string Status { get; set; } = "Pending";
    public DateTime ActivatedAt { get; set; } = DateTime.UtcNow;
    
    public bool SentinelActive { get; set; }
    public bool WatchdogActive { get; set; }
    public bool KorePulseActive { get; set; }
    public bool KoreDoctorActive { get; set; }
    public bool OmniViewActive { get; set; }
    public bool AlertsActive { get; set; }
    public bool MetricsActive { get; set; }
    public bool TracingActive { get; set; }
    
    public List<MonitoringSystemStatus> MonitoringSystems { get; set; } = new();
    public List<string> MonitoringMessages { get; set; } = new();
    public List<string> MonitoringErrors { get; set; } = new();
}

public class MonitoringSystemStatus
{
    public string SystemName { get; set; } = string.Empty;
    public string SystemType { get; set; } = string.Empty;
    public bool IsActive { get; set; }
    public string Status { get; set; } = "Unknown";
    public string Endpoint { get; set; } = string.Empty;
    public DateTime LastHeartbeat { get; set; } = DateTime.UtcNow;
    public Dictionary<string, object> Metadata { get; set; } = new();
}

public class KorenationSovereigntyResult
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string CorrelationId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string Status { get; set; } = "Pending";
    public DateTime EstablishedAt { get; set; } = DateTime.UtcNow;
    
    public bool KoreNationActive { get; set; }
    public bool KoreSocietyActive { get; set; }
    public bool GovernanceActive { get; set; }
    public bool TreasuryActive { get; set; }
    public bool ComplianceActive { get; set; }
    public bool DAOActive { get; set; }
    
    public string SovereigntyHash { get; set; } = string.Empty;
    public string GenesisBlockHash { get; set; } = string.Empty;
    public string KoreChainAnchor { get; set; } = string.Empty;
    
    public List<SovereigntyComponent> SovereigntyComponents { get; set; } = new();
    public List<string> SovereigntyMessages { get; set; } = new();
    public List<string> SovereigntyErrors { get; set; } = new();
}

public class SovereigntyComponent
{
    public string ComponentName { get; set; } = string.Empty;
    public string ComponentType { get; set; } = string.Empty;
    public bool IsActive { get; set; }
    public string Status { get; set; } = "Unknown";
    public string OnChainAddress { get; set; } = string.Empty;
    public DateTime ActivatedAt { get; set; } = DateTime.UtcNow;
    public Dictionary<string, object> Metadata { get; set; } = new();
}

public class GenesisAuditResult
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string CorrelationId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string Status { get; set; } = "Pending";
    public DateTime AuditedAt { get; set; } = DateTime.UtcNow;
    
    public bool ComplianceVerified { get; set; }
    public bool SecurityVerified { get; set; }
    public bool IntegrityVerified { get; set; }
    public bool BlockchainAnchored { get; set; }
    
    public string AuditHash { get; set; } = string.Empty;
    public string BlockchainAnchorHash { get; set; } = string.Empty;
    public string LICKSignature { get; set; } = string.Empty;
    
    public List<AuditEntry> AuditEntries { get; set; } = new();
    public List<string> AuditMessages { get; set; } = new();
    public List<string> AuditErrors { get; set; } = new();
}

public class AuditEntry
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string Category { get; set; } = string.Empty;
    public string Action { get; set; } = string.Empty;
    public string Result { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Hash { get; set; } = string.Empty;
    public Dictionary<string, object> Metadata { get; set; } = new();
}

public class GenesisBroadcastResult
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string CorrelationId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string Status { get; set; } = "Pending";
    public DateTime BroadcastAt { get; set; } = DateTime.UtcNow;
    
    public int TotalTargets { get; set; }
    public int SuccessfulDeliveries { get; set; }
    public int FailedDeliveries { get; set; }
    
    public List<BroadcastTarget> BroadcastTargets { get; set; } = new();
    public List<string> BroadcastMessages { get; set; } = new();
    public List<string> BroadcastErrors { get; set; } = new();
}

public class BroadcastTarget
{
    public string TargetName { get; set; } = string.Empty;
    public string TargetType { get; set; } = string.Empty;
    public string Endpoint { get; set; } = string.Empty;
    public bool Delivered { get; set; }
    public string Status { get; set; } = "Unknown";
    public DateTime DeliveredAt { get; set; } = DateTime.UtcNow;
    public string AcknowledgmentId { get; set; } = string.Empty;
    public Dictionary<string, object> Metadata { get; set; } = new();
}

public class GenesisStatusResult
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public DateTime CheckedAt { get; set; } = DateTime.UtcNow;
    public string OverallStatus { get; set; } = "Unknown";
    public bool IsGenesisReady { get; set; }
    
    public string ValidationStatus { get; set; } = "Unknown";
    public string IntegrationStatus { get; set; } = "Unknown";
    public string DeploymentStatus { get; set; } = "Unknown";
    public string MonitoringStatus { get; set; } = "Unknown";
    public string SovereigntyStatus { get; set; } = "Unknown";
    public string AuditStatus { get; set; } = "Unknown";
    public string BroadcastStatus { get; set; } = "Unknown";
    
    public int TotalModules { get; set; }
    public int ReadyModules { get; set; }
    public int TotalServices { get; set; }
    public int HealthyServices { get; set; }
    
    public Dictionary<string, object> Metadata { get; set; } = new();
}

public class GenesisCompleteResult
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string CorrelationId { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string Status { get; set; } = "Pending";
    public DateTime StartedAt { get; set; }
    public DateTime CompletedAt { get; set; }
    public TimeSpan TotalDuration => CompletedAt - StartedAt;
    
    public GenesisOrchestrationResult? OrchestrationResult { get; set; }
    
    public string GenesisHash { get; set; } = string.Empty;
    public string BlockchainAnchor { get; set; } = string.Empty;
    public string SovereigntyProof { get; set; } = string.Empty;
    public string LICKSignature { get; set; } = string.Empty;
    
    public List<GenesisWorkflowStep> WorkflowSteps { get; set; } = new();
    public List<string> CompletionMessages { get; set; } = new();
    public List<string> CompletionWarnings { get; set; } = new();
    public List<string> CompletionErrors { get; set; } = new();
}

public class GenesisWorkflowStep
{
    public int StepNumber { get; set; }
    public string StepName { get; set; } = string.Empty;
    public string StepDescription { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string Status { get; set; } = "Pending";
    public DateTime StartedAt { get; set; }
    public DateTime CompletedAt { get; set; }
    public TimeSpan Duration => CompletedAt - StartedAt;
    public string ResultHash { get; set; } = string.Empty;
    public Dictionary<string, object> Metadata { get; set; } = new();
}

#endregion

#region Enhanced Genesis Execution Models

/// <summary>
/// Request for enhanced genesis execution with warmup and parallel runs
/// Pattern: 3 sequential warmup runs, then 100 parallel runs with 15 concurrency
/// </summary>
public class EnhancedGenesisRequest
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string KoreId { get; set; } = $"KORE-ENHANCED-GENESIS-{DateTime.UtcNow:yyyyMMddHHmmss}";
    public string Tier { get; set; } = "Enhanced-Genesis-Final-Omega-Prime-Infinity+++";
    public DateTime RequestedAt { get; set; } = DateTime.UtcNow;
    public string RequestedBy { get; set; } = "KoreNet-Enhanced-Genesis-Orchestrator";
    
    public int WarmupRuns { get; set; } = 3;
    public int ParallelRuns { get; set; } = 100;
    public int Concurrency { get; set; } = 15;
    
    public bool EnableFullIntegration { get; set; } = true;
    public bool EnableCrossIntegration { get; set; } = true;
    public bool EnableValidation { get; set; } = true;
    public bool EnableMonitoring { get; set; } = true;
    public bool EnableDeployment { get; set; } = true;
    public bool EnableSovereignty { get; set; } = true;
    public bool EnableAudit { get; set; } = true;
    public bool EnableBroadcast { get; set; } = true;
    public bool EnableFinalCompletion { get; set; } = true;
}

/// <summary>
/// Result of enhanced genesis execution
/// </summary>
public class EnhancedGenesisExecutionResult
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string CorrelationId { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string Status { get; set; } = "Pending";
    public DateTime StartedAt { get; set; }
    public DateTime CompletedAt { get; set; }
    public TimeSpan TotalDuration => CompletedAt - StartedAt;
    
    public int WarmupRunsRequested { get; set; }
    public int ParallelRunsRequested { get; set; }
    public int ConcurrencyUsed { get; set; }
    
    public GenesisWarmupResult? WarmupResult { get; set; }
    public GenesisParallelExecutionResult? ParallelExecutionResult { get; set; }
    public GenesisFinalCompletionResult? FinalCompletionResult { get; set; }
    
    public int TotalRunsExecuted { get; set; }
    public int SuccessfulRuns { get; set; }
    public int FailedRuns { get; set; }
    
    public string GenesisHash { get; set; } = string.Empty;
    public string BlockchainAnchor { get; set; } = string.Empty;
    public string SovereigntyProof { get; set; } = string.Empty;
    public string LICKSignature { get; set; } = string.Empty;
    
    public List<string> ExecutionMessages { get; set; } = new();
    public List<string> ExecutionWarnings { get; set; } = new();
    public List<string> ExecutionErrors { get; set; } = new();
}

/// <summary>
/// Result of warmup runs
/// </summary>
public class GenesisWarmupResult
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string CorrelationId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string Status { get; set; } = "Pending";
    public DateTime StartedAt { get; set; }
    public DateTime CompletedAt { get; set; }
    public TimeSpan Duration => CompletedAt - StartedAt;
    
    public int WarmupRunsRequested { get; set; }
    public int WarmupRunsCompleted { get; set; }
    public int WarmupRunsFailed { get; set; }
    
    public List<GenesisRunResult> WarmupRunResults { get; set; } = new();
    public List<string> WarmupMessages { get; set; } = new();
    public List<string> WarmupErrors { get; set; } = new();
}

/// <summary>
/// Result of parallel genesis execution
/// </summary>
public class GenesisParallelExecutionResult
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string CorrelationId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string Status { get; set; } = "Pending";
    public DateTime StartedAt { get; set; }
    public DateTime CompletedAt { get; set; }
    public TimeSpan Duration => CompletedAt - StartedAt;
    
    public int ParallelRunsRequested { get; set; }
    public int ConcurrencyUsed { get; set; }
    public int ParallelRunsCompleted { get; set; }
    public int ParallelRunsFailed { get; set; }
    
    public double AverageRunDurationMs { get; set; }
    public double MinRunDurationMs { get; set; }
    public double MaxRunDurationMs { get; set; }
    
    public List<GenesisRunResult> ParallelRunResults { get; set; } = new();
    public List<string> ParallelMessages { get; set; } = new();
    public List<string> ParallelErrors { get; set; } = new();
}

/// <summary>
/// Result of a single genesis run
/// </summary>
public class GenesisRunResult
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public int RunNumber { get; set; }
    public string RunType { get; set; } = "Unknown"; // "Warmup" or "Parallel"
    public string CorrelationId { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string Status { get; set; } = "Pending";
    public DateTime StartedAt { get; set; }
    public DateTime CompletedAt { get; set; }
    public TimeSpan Duration => CompletedAt - StartedAt;
    
    public int ModulesIntegrated { get; set; }
    public int BlockchainsConnected { get; set; }
    public int ServicesValidated { get; set; }
    public int IntegrationLinksEstablished { get; set; }
    public int BroadcastsDelivered { get; set; }
    
    public string RunHash { get; set; } = string.Empty;
    public Dictionary<string, object> Metadata { get; set; } = new();
}

/// <summary>
/// Result of final ecosystem completion
/// </summary>
public class GenesisFinalCompletionResult
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string CorrelationId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string Status { get; set; } = "Pending";
    public DateTime CompletedAt { get; set; } = DateTime.UtcNow;
    
    public bool EcosystemIntegrated { get; set; }
    public bool CrossIntegrationComplete { get; set; }
    public bool ValidationComplete { get; set; }
    public bool MonitoringActive { get; set; }
    public bool DeploymentComplete { get; set; }
    public bool SovereigntyEstablished { get; set; }
    public bool AuditComplete { get; set; }
    public bool BroadcastComplete { get; set; }
    
    public string FinalGenesisHash { get; set; } = string.Empty;
    public string FinalBlockchainAnchor { get; set; } = string.Empty;
    public string FinalSovereigntyProof { get; set; } = string.Empty;
    public string FinalLICKSignature { get; set; } = string.Empty;
    
    public KorenationSovereigntyResult? SovereigntyResult { get; set; }
    public GenesisAuditResult? AuditResult { get; set; }
    public GenesisBroadcastResult? BroadcastResult { get; set; }
    
    public List<string> CompletionMessages { get; set; } = new();
    public List<string> CompletionErrors { get; set; } = new();
}

#endregion

#region Enhanced Ecosystem Integration Models

/// <summary>
/// Request for escrow smart contract integration
/// 8-step workflow: validation, contract, reserve, instruction, sign-off, UETR, monitor, release
/// </summary>
public class EscrowIntegrationRequest
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string DebtorSSI { get; set; } = string.Empty;
    public string CreditorSSI { get; set; } = string.Empty;
    public string BeneficiaryName { get; set; } = string.Empty;
    public string BeneficiaryAccount { get; set; } = string.Empty;
    public string OriginatorName { get; set; } = string.Empty;
    public string OriginatorAccount { get; set; } = string.Empty;
    public string ValueDate { get; set; } = DateTime.UtcNow.ToString("yyyy-MM-dd");
    public string PaymentRail { get; set; } = "SWIFT"; // SWIFT, RTGS, ACH, Blockchain
    
    public List<string> RequiredSigners { get; set; } = new() { "Treasury_Signer", "Legal_Signer" };
    public int DisputeWindowHours { get; set; } = 24;
    public int BankConfirmationTimeoutMinutes { get; set; } = 120;
    
    public bool EnableOnChainAnchor { get; set; } = true;
    public string AnchorBlockchain { get; set; } = "KoreChain";
}

/// <summary>
/// Result of escrow smart contract integration
/// </summary>
public class EscrowIntegrationResult
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string CorrelationId { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string Status { get; set; } = "Pending";
    public DateTime CompletedAt { get; set; } = DateTime.UtcNow;
    
    public string EscrowId { get; set; } = string.Empty;
    public string EscrowAddress { get; set; } = string.Empty;
    public string ContractHash { get; set; } = string.Empty;
    public string OnChainAnchorTx { get; set; } = string.Empty;
    public string TreasuryHoldId { get; set; } = string.Empty;
    public string UETR { get; set; } = string.Empty;
    public string BankInstructionRef { get; set; } = string.Empty;
    public string MultisigReleaseTx { get; set; } = string.Empty;
    
    public bool ValidationComplete { get; set; }
    public bool ContractCreated { get; set; }
    public bool FundsReserved { get; set; }
    public bool InstructionSent { get; set; }
    public bool DualSignOffComplete { get; set; }
    public bool UETRAttached { get; set; }
    public bool BankConfirmationReceived { get; set; }
    public bool MultisigReleaseComplete { get; set; }
    
    public List<EscrowWorkflowStep> WorkflowSteps { get; set; } = new();
    public List<string> Messages { get; set; } = new();
    public List<string> Errors { get; set; } = new();
}

public class EscrowWorkflowStep
{
    public int StepNumber { get; set; }
    public string StepName { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string Status { get; set; } = "Pending";
    public DateTime CompletedAt { get; set; }
    public string ResultHash { get; set; } = string.Empty;
    public Dictionary<string, object> Metadata { get; set; } = new();
}

/// <summary>
/// Request for KoreRouter integration
/// </summary>
public class KoreRouterIntegrationRequest
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string SourceCorridor { get; set; } = string.Empty;
    public string DestinationCorridor { get; set; } = string.Empty;
    public List<string> PreferredRails { get; set; } = new() { "SWIFT", "RTGS", "Blockchain" };
    public decimal MaxFeePercent { get; set; } = 1.0m;
    public int MaxSettlementTimeMinutes { get; set; } = 60;
    public bool RequireComplianceCheck { get; set; } = true;
}

/// <summary>
/// Result of KoreRouter integration
/// </summary>
public class KoreRouterIntegrationResult
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string CorrelationId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string Status { get; set; } = "Pending";
    public DateTime CompletedAt { get; set; } = DateTime.UtcNow;
    
    public string SelectedRoute { get; set; } = string.Empty;
    public string SelectedRail { get; set; } = string.Empty;
    public decimal EstimatedFee { get; set; }
    public decimal FeePercent { get; set; }
    public int EstimatedSettlementMinutes { get; set; }
    public List<string> AlternativeRoutes { get; set; } = new();
    public bool ComplianceCheckPassed { get; set; }
    public string RoutingPolicyVersion { get; set; } = string.Empty;
    
    public List<string> Messages { get; set; } = new();
    public List<string> Errors { get; set; } = new();
}

/// <summary>
/// Request for KoreOracle integration
/// </summary>
public class KoreOracleIntegrationRequest
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    
    public List<string> FeedPairs { get; set; } = new() { "BTC/USD", "ETH/USD", "EUR/USD", "ZAR/USD" };
    public bool SyncAllFeeds { get; set; } = true;
    public bool ValidateIntegrity { get; set; } = true;
    public int MaxStalenessSeconds { get; set; } = 300;
}

/// <summary>
/// Result of KoreOracle integration
/// </summary>
public class KoreOracleIntegrationResult
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string CorrelationId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string Status { get; set; } = "Pending";
    public DateTime CompletedAt { get; set; } = DateTime.UtcNow;
    
    public int FeedsSynced { get; set; }
    public int FeedsFailed { get; set; }
    public bool IntegrityValid { get; set; }
    public List<OracleFeedStatus> FeedStatuses { get; set; } = new();
    
    public List<string> Messages { get; set; } = new();
    public List<string> Errors { get; set; } = new();
}

public class OracleFeedStatus
{
    public string Pair { get; set; } = string.Empty;
    public decimal Price { get; set; }
    public DateTime LastUpdated { get; set; }
    public bool IsStale { get; set; }
    public string Provider { get; set; } = string.Empty;
    public string SignatureValid { get; set; } = string.Empty;
}

/// <summary>
/// Request for AI/ML persona integration
/// Personas: inspector_gadget, bryan_fury, hard_kore, sentinel_sniff, hummingbird
/// </summary>
public class PersonaIntegrationRequest
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    
    public List<string> PersonaIds { get; set; } = new() 
    { 
        "inspector_gadget", 
        "bryan_fury", 
        "hard_kore", 
        "sentinel_sniff", 
        "hummingbird",
        "acribe"
    };
    public string AssessmentContext { get; set; } = "genesis_orchestration";
    public bool RunFraudRiskAssessment { get; set; } = true;
    public bool RunOperationalReadiness { get; set; } = true;
    public Dictionary<string, object> InputData { get; set; } = new();
}

/// <summary>
/// Result of AI/ML persona integration
/// </summary>
public class PersonaIntegrationResult
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string CorrelationId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string Status { get; set; } = "Pending";
    public DateTime CompletedAt { get; set; } = DateTime.UtcNow;
    
    public int PersonasActivated { get; set; }
    public int PersonasFailed { get; set; }
    public List<PersonaAssessmentResult> PersonaResults { get; set; } = new();
    public FraudRiskResult? FraudRiskAssessment { get; set; }
    public OperationalReadinessResult? OperationalReadiness { get; set; }
    
    public List<string> Messages { get; set; } = new();
    public List<string> Errors { get; set; } = new();
}

public class PersonaAssessmentResult
{
    public string PersonaId { get; set; } = string.Empty;
    public string PersonaName { get; set; } = string.Empty;
    public bool Activated { get; set; }
    public string Status { get; set; } = "Pending";
    public List<string> Findings { get; set; } = new();
    public List<string> RecommendedActions { get; set; } = new();
    public double ConfidenceScore { get; set; }
    public string ModelVersion { get; set; } = string.Empty;
}

public class FraudRiskResult
{
    public string RiskLevel { get; set; } = "Low"; // Low, Medium, High, Critical
    public double RiskScore { get; set; }
    public List<string> Signals { get; set; } = new();
    public string Decision { get; set; } = "Approve";
    public string Rationale { get; set; } = string.Empty;
}

public class OperationalReadinessResult
{
    public bool Ready { get; set; }
    public double ReadinessScore { get; set; }
    public List<string> SLOChecks { get; set; } = new();
    public List<string> Gaps { get; set; } = new();
    public int MonitoringCoverage { get; set; }
}

/// <summary>
/// Request for Sentinel and Hummingbird integration
/// </summary>
public class SentinelIntegrationRequest
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    
    public bool ActivateSentinel { get; set; } = true;
    public bool ActivateHummingbird { get; set; } = true;
    public bool ActivateWatchdog { get; set; } = true;
    public bool ActivateKorePulse { get; set; } = true;
    public bool ActivateKoreDoctor { get; set; } = true;
    
    public List<string> MonitoringTargets { get; set; } = new();
    public int AlertThresholdMs { get; set; } = 5000;
    public bool EnableRealTimeAlerts { get; set; } = true;
}

/// <summary>
/// Result of Sentinel and Hummingbird integration
/// </summary>
public class SentinelIntegrationResult
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string CorrelationId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string Status { get; set; } = "Pending";
    public DateTime CompletedAt { get; set; } = DateTime.UtcNow;
    
    public bool SentinelActive { get; set; }
    public bool HummingbirdActive { get; set; }
    public bool WatchdogActive { get; set; }
    public bool KorePulseActive { get; set; }
    public bool KoreDoctorActive { get; set; }
    
    public int TargetsMonitored { get; set; }
    public int AlertsConfigured { get; set; }
    public string SentinelEndpoint { get; set; } = string.Empty;
    public string HummingbirdEndpoint { get; set; } = string.Empty;
    
    public List<string> Messages { get; set; } = new();
    public List<string> Errors { get; set; } = new();
}

/// <summary>
/// Request for deep blockchain integration
/// Chains: Bitcoin, Ethereum, Tron, Polygon, BSC, Avalanche, Arbitrum, Solana, KoreChain, Stellar
/// </summary>
public class BlockchainDeepIntegrationRequest
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    
    public List<string> TargetChains { get; set; } = new()
    {
        "Bitcoin", "Ethereum", "Tron", "Polygon", "BSC",
        "Avalanche", "Arbitrum", "Solana", "KoreChain", "Stellar"
    };
    public bool ValidateConnectivity { get; set; } = true;
    public bool SyncBridges { get; set; } = true;
    public bool EnableAnchoring { get; set; } = true;
    public bool EnableBroadcast { get; set; } = true;
}

/// <summary>
/// Result of deep blockchain integration
/// </summary>
public class BlockchainDeepIntegrationResult
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string CorrelationId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string Status { get; set; } = "Pending";
    public DateTime CompletedAt { get; set; } = DateTime.UtcNow;
    
    public int ChainsConnected { get; set; }
    public int ChainsFailed { get; set; }
    public int BridgesSynced { get; set; }
    public List<ChainConnectivityStatus> ChainStatuses { get; set; } = new();
    
    public List<string> Messages { get; set; } = new();
    public List<string> Errors { get; set; } = new();
}

public class ChainConnectivityStatus
{
    public string ChainName { get; set; } = string.Empty;
    public int ChainId { get; set; }
    public bool Connected { get; set; }
    public bool RPCReachable { get; set; }
    public bool SignerAvailable { get; set; }
    public bool BridgeActive { get; set; }
    public string Endpoint { get; set; } = string.Empty;
    public int LatencyMs { get; set; }
    public string LastBlockHash { get; set; } = string.Empty;
}

/// <summary>
/// Request for global audit integration
/// </summary>
public class GlobalAuditIntegrationRequest
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    
    public bool ExecuteQuantumVerification { get; set; } = true;
    public bool ExecuteMultiverseValidation { get; set; } = true;
    public bool GenerateLICKSignature { get; set; } = true;
    public bool AnchorToBlockchain { get; set; } = true;
    public string AnchorChain { get; set; } = "KoreChain";
    
    public List<string> AuditTargets { get; set; } = new()
    {
        "Escrow", "Router", "Oracle", "Personas", "Sentinel",
        "Blockchain", "Treasury", "Compliance", "Governance"
    };
}

/// <summary>
/// Result of global audit integration
/// </summary>
public class GlobalAuditIntegrationResult
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string CorrelationId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string Status { get; set; } = "Pending";
    public DateTime CompletedAt { get; set; } = DateTime.UtcNow;
    
    public bool QuantumVerificationPassed { get; set; }
    public bool MultiverseValidationPassed { get; set; }
    public string LICKSignature { get; set; } = string.Empty;
    public string BlockchainAnchorTx { get; set; } = string.Empty;
    public string AuditHash { get; set; } = string.Empty;
    
    public int TargetsAudited { get; set; }
    public int TargetsPassed { get; set; }
    public int TargetsFailed { get; set; }
    public List<AuditTargetResult> TargetResults { get; set; } = new();
    
    public List<string> Messages { get; set; } = new();
    public List<string> Errors { get; set; } = new();
}

public class AuditTargetResult
{
    public string TargetName { get; set; } = string.Empty;
    public bool Passed { get; set; }
    public string Status { get; set; } = "Pending";
    public List<string> Findings { get; set; } = new();
    public string AuditHash { get; set; } = string.Empty;
}

/// <summary>
/// Request for omega-prime-infinity+++ orchestration
/// Pattern: 2 warmup runs, then 100 parallel runs with 10 concurrency
/// </summary>
public class OmegaPrimeInfinityOrchestrationRequest
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string Tier { get; set; } = "Omega-Omega-Prime-Infinity+++";
    
    public int WarmupRuns { get; set; } = 2;
    public int ParallelRuns { get; set; } = 100;
    public int Concurrency { get; set; } = 10;
    
    public bool EnableEscrowIntegration { get; set; } = true;
    public bool EnableRouterIntegration { get; set; } = true;
    public bool EnableOracleIntegration { get; set; } = true;
    public bool EnablePersonaIntegration { get; set; } = true;
    public bool EnableSentinelIntegration { get; set; } = true;
    public bool EnableBlockchainIntegration { get; set; } = true;
    public bool EnableGlobalAudit { get; set; } = true;
    public bool EnableKorenationSovereignty { get; set; } = true;
}

/// <summary>
/// Result of omega-prime-infinity+++ orchestration
/// </summary>
public class OmegaPrimeInfinityOrchestrationResult
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string CorrelationId { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string Status { get; set; } = "Pending";
    public DateTime StartedAt { get; set; }
    public DateTime CompletedAt { get; set; }
    public TimeSpan TotalDuration => CompletedAt - StartedAt;
    
    public int WarmupRunsCompleted { get; set; }
    public int ParallelRunsCompleted { get; set; }
    public int TotalRunsExecuted { get; set; }
    public int SuccessfulRuns { get; set; }
    public int FailedRuns { get; set; }
    
    public EscrowIntegrationResult? EscrowResult { get; set; }
    public KoreRouterIntegrationResult? RouterResult { get; set; }
    public KoreOracleIntegrationResult? OracleResult { get; set; }
    public PersonaIntegrationResult? PersonaResult { get; set; }
    public SentinelIntegrationResult? SentinelResult { get; set; }
    public BlockchainDeepIntegrationResult? BlockchainResult { get; set; }
    public GlobalAuditIntegrationResult? AuditResult { get; set; }
    public KorenationSovereigntyResult? SovereigntyResult { get; set; }
    
    public string OmegaHash { get; set; } = string.Empty;
    public string BlockchainAnchor { get; set; } = string.Empty;
    public string SovereigntyProof { get; set; } = string.Empty;
    public string LICKSignature { get; set; } = string.Empty;
    
    public List<string> ExecutionMessages { get; set; } = new();
    public List<string> ExecutionWarnings { get; set; } = new();
    public List<string> ExecutionErrors { get; set; } = new();
}

#endregion
