namespace KoreOrchestrator.Module.Services;

/// <summary>
/// Omega Celestial Sovereign Portal Service Interface
/// Provides unified access to all KoreNet modules with quantum-grade security
/// and comprehensive cross-module integration at omega-ultra-prime-infinity+++ level
/// </summary>
public interface IOmegaCelestialPortalService
{
    // Core Portal Operations
    Task<OmegaPortalOverview> GetOmegaPortalOverviewAsync();
    Task<OmegaSystemHealth> GetOmegaSystemHealthAsync();
    Task<OmegaModuleStatusCollection> GetAllModuleStatusesAsync();
    
    // Quantum Security Operations
    Task<QuantumSecurityStatus> GetQuantumSecurityStatusAsync();
    Task<QuantumValidationResult> ValidateQuantumSecurityAsync(QuantumValidationRequest request);
    
    // Global Audit Operations
    Task<GlobalAuditOverview> GetGlobalAuditOverviewAsync();
    Task<GlobalAuditResult> ExecuteGlobalAuditAsync(GlobalAuditRequest request);
    Task<IEnumerable<AuditTrailEntry>> GetComprehensiveAuditTrailAsync(DateTime from, DateTime to);
    
    // OneKore Integration
    Task<OneKoreStatus> GetOneKoreStatusAsync();
    Task<OneKoreOperationResult> ExecuteOneKoreOperationAsync(OneKoreOperationRequest request);
    
    // KoreHQ Operations
    Task<KoreHQDashboard> GetKoreHQDashboardAsync();
    Task<KoreHQOperationResult> ExecuteKoreHQOperationAsync(KoreHQOperationRequest request);
    
    // KoreNation Operations
    Task<KoreNationStatus> GetKoreNationStatusAsync();
    Task<KoreNationOperationResult> ExecuteKoreNationOperationAsync(KoreNationOperationRequest request);
    Task<CitizenshipValidationResult> ValidateCitizenshipAsync(CitizenshipValidationRequest request);
    
    // Cross-Module Integration
    Task<CrossModuleIntegrationStatus> GetCrossModuleIntegrationStatusAsync();
    Task<CrossModuleOperationResult> ExecuteCrossModuleOperationAsync(CrossModuleOperationRequest request);
    
    // Treasury Hub Integration
    Task<TreasuryHubStatus> GetTreasuryHubStatusAsync();
    Task<TreasuryOperationResult> ExecuteTreasuryOperationAsync(TreasuryOperationRequest request);
    
    // Escrow Smart Contract Integration
    Task<EscrowContractStatus> GetEscrowContractStatusAsync();
    Task<EscrowOperationResult> ExecuteEscrowOperationAsync(EscrowOperationRequest request);
    
    // KoreRouter Integration
    Task<KoreRouterStatus> GetKoreRouterStatusAsync();
    Task<RoutingResult> ExecuteIntelligentRoutingAsync(RoutingRequest request);
    
    // KoreOracle Integration
    Task<KoreOracleStatus> GetKoreOracleStatusAsync();
    Task<OracleDataResult> GetOracleDataAsync(OracleDataRequest request);
    
    // ULL (Universal Liquidity Ledger) Integration
    Task<ULLStatus> GetULLStatusAsync();
    Task<PortalULLBroadcastResult> BroadcastToULLAsync(PortalULLBroadcastRequest request);
    
    // Blockchain Integration
    Task<BlockchainNetworkStatus> GetBlockchainNetworkStatusAsync();
    Task<BlockchainOperationResult> ExecuteBlockchainOperationAsync(BlockchainOperationRequest request);
    
    // Compliance Integration
    Task<ComplianceOverviewStatus> GetComplianceOverviewAsync();
    Task<ComplianceValidationResult> ValidateComplianceAsync(ComplianceValidationRequest request);
    
    // Report Generation
    Task<OmegaReportResult> GenerateOmegaReportAsync(OmegaReportRequest request);
    
    // Health Monitoring
    Task<OmegaHealthCheckResult> PerformOmegaHealthCheckAsync();
}

#region Request/Response Models

public sealed record OmegaPortalOverview(
    string PortalId,
    string PortalVersion,
    string SecurityLevel,
    DateTime Timestamp,
    OmegaSystemHealth SystemHealth,
    OmegaModuleStatusCollection ModuleStatuses,
    QuantumSecurityStatus QuantumSecurity,
    CrossModuleIntegrationStatus CrossModuleIntegration,
    Dictionary<string, object> ExtendedMetadata
);

public sealed record OmegaSystemHealth(
    string OverallStatus,
    double CpuUsagePercent,
    double MemoryUsagePercent,
    double DiskUsagePercent,
    long ActiveConnections,
    long RequestsPerSecond,
    double AverageLatencyMs,
    int TotalModules,
    int HealthyModules,
    int DegradedModules,
    int FailedModules,
    Dictionary<string, ServiceEndpointStatus> ServiceEndpoints
);

public sealed record ServiceEndpointStatus(
    string ServiceName,
    string Endpoint,
    string Status,
    DateTime LastHealthCheck,
    double LatencyMs,
    int ErrorCount24h
);

public sealed record OmegaModuleStatusCollection(
    int TotalModules,
    int HealthyModules,
    int DegradedModules,
    int FailedModules,
    IEnumerable<OmegaModuleStatus> Modules
);

public sealed record OmegaModuleStatus(
    string ModuleName,
    string ModuleType,
    string Status,
    string Version,
    DateTime LastHealthCheck,
    long RequestsProcessed,
    long ErrorCount,
    double AverageLatencyMs,
    double Uptime,
    Dictionary<string, object> CustomMetrics
);

public sealed record QuantumSecurityStatus(
    string SecurityLevel,
    bool QuantumResistantEnabled,
    bool PostQuantumCryptographyEnabled,
    string EncryptionAlgorithm,
    string SignatureAlgorithm,
    DateTime LastKeyRotation,
    DateTime NextKeyRotation,
    Dictionary<string, bool> SecurityFeatures
);

public sealed record QuantumValidationRequest(
    string OperationType,
    string SecurityLevel,
    Dictionary<string, object> Parameters
);

public sealed record QuantumValidationResult(
    bool IsValid,
    string ValidationLevel,
    string SecurityGrade,
    DateTime ValidatedAt,
    Dictionary<string, object> ValidationDetails
);

public sealed record GlobalAuditOverview(
    long TotalAuditEntries,
    long EntriesLast24h,
    long EntriesLast7d,
    int PendingReviews,
    int FlaggedItems,
    double ComplianceRate,
    DateTime LastAuditTimestamp,
    Dictionary<string, long> EntriesByCategory
);

public sealed record GlobalAuditRequest(
    string AuditType,
    string Scope,
    DateTime? FromDate,
    DateTime? ToDate,
    Dictionary<string, object> Parameters
);

public sealed record GlobalAuditResult(
    string AuditId,
    string AuditType,
    string Status,
    DateTime ExecutedAt,
    int ItemsAudited,
    int IssuesFound,
    Dictionary<string, object> AuditFindings
);

public sealed record AuditTrailEntry(
    string EntryId,
    DateTime Timestamp,
    string UserId,
    string UserEmail,
    string Action,
    string Resource,
    string ResourceType,
    string Details,
    string IpAddress,
    string SessionId,
    bool Success,
    Dictionary<string, object> Metadata
);

public sealed record OneKoreStatus(
    string Status,
    string Version,
    int ActiveUsers,
    int TotalTransactions,
    decimal TotalVolume,
    DateTime LastActivity,
    Dictionary<string, object> Metrics
);

public sealed record OneKoreOperationRequest(
    string OperationType,
    string UserId,
    Dictionary<string, object> Parameters
);

public sealed record OneKoreOperationResult(
    string OperationId,
    string Status,
    DateTime ExecutedAt,
    Dictionary<string, object> Results
);

public sealed record KoreHQDashboard(
    string HQStatus,
    int ActiveOperators,
    int PendingApprovals,
    int ActiveWorkflows,
    decimal TotalManagedAssets,
    Dictionary<string, object> DepartmentStatuses,
    Dictionary<string, object> Metrics
);

public sealed record KoreHQOperationRequest(
    string OperationType,
    string Department,
    string Priority,
    Dictionary<string, object> Parameters
);

public sealed record KoreHQOperationResult(
    string OperationId,
    string Status,
    string ApprovalStatus,
    DateTime ExecutedAt,
    Dictionary<string, object> Results
);

public sealed record KoreNationStatus(
    string NationStatus,
    long TotalCitizens,
    long ActiveCitizens,
    int PendingApplications,
    int IssuedPassports,
    Dictionary<string, long> CitizensByLevel,
    Dictionary<string, object> NationMetrics
);

public sealed record KoreNationOperationRequest(
    string OperationType,
    string CitizenId,
    string PassportType,
    Dictionary<string, object> Parameters
);

public sealed record KoreNationOperationResult(
    string OperationId,
    string Status,
    string PassportId,
    DateTime ExecutedAt,
    Dictionary<string, object> Results
);

public sealed record CitizenshipValidationRequest(
    string CitizenId,
    string ValidationType,
    Dictionary<string, object> Parameters
);

public sealed record CitizenshipValidationResult(
    bool IsValid,
    string CitizenshipLevel,
    string PassportStatus,
    DateTime ValidatedAt,
    Dictionary<string, object> ValidationDetails
);

public sealed record CrossModuleIntegrationStatus(
    string OverallStatus,
    int TotalIntegrations,
    int ActiveIntegrations,
    int DegradedIntegrations,
    int FailedIntegrations,
    Dictionary<string, ModuleIntegrationStatus> ModuleIntegrations
);

public sealed record ModuleIntegrationStatus(
    string ModuleName,
    string Status,
    DateTime LastSync,
    int PendingOperations,
    double LatencyMs,
    string ErrorMessage
);

public sealed record CrossModuleOperationRequest(
    string OperationType,
    IEnumerable<string> TargetModules,
    string CoordinationMode,
    Dictionary<string, object> Parameters
);

public sealed record CrossModuleOperationResult(
    string OperationId,
    string Status,
    DateTime ExecutedAt,
    Dictionary<string, ModuleOperationResult> ModuleResults
);

public sealed record ModuleOperationResult(
    string ModuleName,
    string Status,
    DateTime ExecutedAt,
    Dictionary<string, object> Results
);

public sealed record TreasuryHubStatus(
    string Status,
    decimal TotalBalance,
    Dictionary<string, decimal> BalanceByCurrency,
    int ActiveVaults,
    int PendingOperations,
    DateTime LastSync,
    Dictionary<string, object> TreasuryMetrics
);

public sealed record TreasuryOperationRequest(
    string OperationType,
    string VaultId,
    decimal Amount,
    string Currency,
    Dictionary<string, object> Parameters
);

public sealed record TreasuryOperationResult(
    string OperationId,
    string Status,
    string TransactionId,
    DateTime ExecutedAt,
    Dictionary<string, object> Results
);

public sealed record EscrowContractStatus(
    string Status,
    int ActiveContracts,
    int PendingReleases,
    decimal TotalEscrowedAmount,
    Dictionary<string, int> ContractsByNetwork,
    Dictionary<string, object> EscrowMetrics
);

public sealed record EscrowOperationRequest(
    string OperationType,
    string ContractId,
    string Network,
    decimal Amount,
    string Currency,
    Dictionary<string, object> Parameters
);

public sealed record EscrowOperationResult(
    string OperationId,
    string Status,
    string ContractAddress,
    string TransactionHash,
    DateTime ExecutedAt,
    Dictionary<string, object> Results
);

public sealed record KoreRouterStatus(
    string Status,
    int ActiveRoutes,
    int OptimizedRoutes,
    double AverageRoutingTimeMs,
    Dictionary<string, int> RoutesByType,
    Dictionary<string, object> RouterMetrics
);

public sealed record RoutingRequest(
    string SourceModule,
    string DestinationModule,
    string RoutingStrategy,
    Dictionary<string, object> Parameters
);

public sealed record RoutingResult(
    string RoutingId,
    string Status,
    string SelectedRoute,
    double RoutingTimeMs,
    Dictionary<string, object> RouteDetails
);

public sealed record KoreOracleStatus(
    string Status,
    int ActiveFeeds,
    int DataSources,
    DateTime LastUpdate,
    Dictionary<string, object> FeedStatuses,
    Dictionary<string, object> OracleMetrics
);

public sealed record OracleDataRequest(
    string DataType,
    string FeedId,
    Dictionary<string, object> Parameters
);

public sealed record OracleDataResult(
    string RequestId,
    string DataType,
    object Data,
    DateTime Timestamp,
    string Source,
    Dictionary<string, object> Metadata
);

public sealed record ULLStatus(
    string Status,
    decimal TotalLiquidity,
    int ConnectedNodes,
    int ActiveBroadcasts,
    DateTime LastBroadcast,
    Dictionary<string, decimal> LiquidityByAsset,
    Dictionary<string, object> ULLMetrics
);

public sealed record PortalULLBroadcastRequest(
    string BroadcastType,
    string OperationId,
    IEnumerable<string> TargetSystems,
    Dictionary<string, object> BroadcastData
);

public sealed record PortalULLBroadcastResult(
    string BroadcastId,
    string Status,
    int NodesReached,
    DateTime BroadcastedAt,
    Dictionary<string, string> NodeResponses
);

public sealed record BlockchainNetworkStatus(
    string OverallStatus,
    int SupportedNetworks,
    int ActiveNetworks,
    long TotalTransactionsAnchored,
    DateTime LastAnchor,
    Dictionary<string, NetworkStatus> Networks
);

public sealed record NetworkStatus(
    string NetworkName,
    string Status,
    long BlockHeight,
    DateTime LastBlock,
    double GasPrice,
    int PendingTransactions
);

public sealed record BlockchainOperationRequest(
    string OperationType,
    string Network,
    string ContractAddress,
    Dictionary<string, object> Parameters
);

public sealed record BlockchainOperationResult(
    string OperationId,
    string Status,
    string TransactionHash,
    string Network,
    DateTime ExecutedAt,
    Dictionary<string, object> Results
);

public sealed record ComplianceOverviewStatus(
    string OverallStatus,
    double ComplianceRate,
    int TotalScreenings,
    int PendingReviews,
    int FlaggedTransactions,
    DateTime LastAudit,
    Dictionary<string, int> ScreeningsByType,
    Dictionary<string, object> ComplianceMetrics
);

public sealed record ComplianceValidationRequest(
    string ValidationType,
    string EntityId,
    string EntityType,
    Dictionary<string, object> Parameters
);

public sealed record ComplianceValidationResult(
    string ValidationId,
    bool IsCompliant,
    string ComplianceLevel,
    DateTime ValidatedAt,
    IEnumerable<string> Flags,
    Dictionary<string, object> ValidationDetails
);

public sealed record OmegaReportRequest(
    string ReportType,
    DateTime FromDate,
    DateTime ToDate,
    string Format,
    IEnumerable<string> IncludeSections,
    Dictionary<string, object> Parameters
);

public sealed record OmegaReportResult(
    string ReportId,
    string ReportType,
    string Status,
    string DownloadUrl,
    DateTime GeneratedAt,
    Dictionary<string, object> ReportSummary
);

public sealed record OmegaHealthCheckResult(
    string OverallStatus,
    DateTime CheckedAt,
    int TotalChecks,
    int PassedChecks,
    int FailedChecks,
    Dictionary<string, HealthCheckDetail> CheckResults
);

public sealed record HealthCheckDetail(
    string CheckName,
    string Status,
    string Message,
    double DurationMs,
    Dictionary<string, object> Details
);

#endregion
