namespace Treasury.Module.Services;

public interface ITreasuryService
{
    // Core Treasury Operations
    Task<TreasuryOperationResult> AllocateFundsAsync(FundAllocationRequest request, CancellationToken cancellationToken = default);
    Task<TreasuryOperationResult> TransferToReserveAsync(ReserveTransferRequest request, CancellationToken cancellationToken = default);
    Task<TreasuryOperationResult> ProcessDisbursementAsync(DisbursementRequest request, CancellationToken cancellationToken = default);
    
    // Balance Management
    Task<TreasuryBalanceResult> GetTreasuryBalanceAsync(string treasuryId, CancellationToken cancellationToken = default);
    Task<TreasuryBalanceResult> GetAggregatedBalanceAsync(CancellationToken cancellationToken = default);
    Task<ReserveStatusResult> GetReserveStatusAsync(string reserveType, CancellationToken cancellationToken = default);
    
    // Liquidity Operations
    Task<LiquidityOperationResult> ManageLiquidityAsync(LiquidityManagementRequest request, CancellationToken cancellationToken = default);
    Task<LiquidityOperationResult> RebalancePoolsAsync(PoolRebalanceRequest request, CancellationToken cancellationToken = default);
    
    // Compliance & Reporting
    Task<TreasuryReportResult> GenerateTreasuryReportAsync(TreasuryReportRequest request, CancellationToken cancellationToken = default);
    Task<ComplianceCheckResult> ValidateTreasuryComplianceAsync(string treasuryId, CancellationToken cancellationToken = default);
    
    // Health
    Task<HealthCheckResult> GetHealthAsync();
}

// Request/Response Models
public record FundAllocationRequest(
    string TreasuryId,
    string DestinationVaultId,
    decimal Amount,
    string Currency,
    string Purpose,
    string[] AuthorizedSigners
);

public record ReserveTransferRequest(
    string SourceTreasuryId,
    string ReserveType,
    decimal Amount,
    string Currency,
    string Justification,
    string[] AuthorizedSigners
);

public record DisbursementRequest(
    string TreasuryId,
    string BeneficiaryId,
    decimal Amount,
    string Currency,
    string DisbursementType,
    Dictionary<string, string> Metadata
);

public record LiquidityManagementRequest(
    string PoolId,
    string Operation,
    decimal Amount,
    string Currency,
    string[] AuthorizedSigners
);

public record PoolRebalanceRequest(
    string[] PoolIds,
    Dictionary<string, decimal> TargetAllocations,
    string RebalanceStrategy
);

public record TreasuryReportRequest(
    string TreasuryId,
    DateTime StartDate,
    DateTime EndDate,
    string ReportType,
    string[] IncludeSections
);

public record TreasuryOperationResult(
    bool Success,
    string OperationId,
    string Message,
    decimal ProcessedAmount,
    string Currency,
    DateTime ProcessedAt,
    Dictionary<string, object> Details
);

public record TreasuryBalanceResult(
    bool Success,
    string TreasuryId,
    decimal TotalBalance,
    decimal AvailableBalance,
    decimal ReservedBalance,
    string Currency,
    Dictionary<string, decimal> BalancesByType,
    DateTime AsOf
);

public record ReserveStatusResult(
    bool Success,
    string ReserveType,
    decimal CurrentBalance,
    decimal MinimumRequired,
    decimal MaximumAllowed,
    double UtilizationPercentage,
    string Status,
    DateTime LastUpdated
);

public record LiquidityOperationResult(
    bool Success,
    string OperationId,
    string PoolId,
    decimal PreOperationBalance,
    decimal PostOperationBalance,
    string Message,
    DateTime ProcessedAt
);

public record TreasuryReportResult(
    bool Success,
    string ReportId,
    string ReportType,
    byte[] ReportData,
    string ContentType,
    DateTime GeneratedAt,
    Dictionary<string, object> Summary
);

public record ComplianceCheckResult(
    bool IsCompliant,
    string TreasuryId,
    double ComplianceScore,
    string[] PassedChecks,
    string[] FailedChecks,
    string[] Recommendations,
    DateTime CheckedAt
);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp);
