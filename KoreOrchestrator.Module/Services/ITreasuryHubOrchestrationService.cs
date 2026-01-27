using KoreOrchestrator.Module.Models;

namespace KoreOrchestrator.Module.Services;

public interface ITreasuryHubOrchestrationService
{
    Task<TreasuryHubOrchestrationResponse> ExecuteTreasuryOperationAsync(TreasuryHubOrchestrationRequest request, CancellationToken ct = default);
    Task<TreasuryHubOrchestrationResponse> AllocateFundsWithOrchestrationAsync(TreasuryAllocationRequest request, CancellationToken ct = default);
    Task<TreasuryHubOrchestrationResponse> ExecuteMultiVaultTransferAsync(MultiVaultTransferRequest request, CancellationToken ct = default);
    Task<TreasuryHubOrchestrationResponse> ManageLiquidityPoolsAsync(LiquidityPoolManagementRequest request, CancellationToken ct = default);
    Task<TreasuryHubOrchestrationResponse> ExecuteEscrowSettlementAsync(EscrowSettlementRequest request, CancellationToken ct = default);
    Task<TreasuryHubOrchestrationResponse> ProcessReserveOperationAsync(ReserveOperationRequest request, CancellationToken ct = default);
    Task<TreasuryHubOrchestrationResponse> GenerateComprehensiveTreasuryReportAsync(TreasuryReportGenerationRequest request, CancellationToken ct = default);
    Task<TreasuryHubOrchestrationResponse> ValidateTreasuryComplianceAsync(TreasuryComplianceValidationRequest request, CancellationToken ct = default);
    Task<TreasuryHubOrchestrationResponse> SyncTreasuryWithMasterVaultAsync(TreasurySyncRequest request, CancellationToken ct = default);
    Task<TreasuryHubOrchestrationResponse> BroadcastTreasuryOperationToULLAsync(ULLBroadcastRequest request, CancellationToken ct = default);
    Task<TreasuryHubBalanceResponse> GetAggregatedTreasuryBalanceAsync(string treasuryId, CancellationToken ct = default);
    Task<TreasuryHubHealthResponse> GetTreasuryHubHealthAsync(CancellationToken ct = default);
}

public record TreasuryHubOrchestrationRequest
{
    // PRODUCTION: ID generation requires real KoreID service integration
    // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
    public string TreasuryId { get; init; } = string.Empty;
    public string OperationType { get; init; } = string.Empty;
    public string SourceVaultId { get; init; } = string.Empty;
    public string DestinationVaultId { get; init; } = string.Empty;
    public decimal Amount { get; init; }
    public string Currency { get; init; } = "USD";
    public string[] AuthorizedSigners { get; init; } = Array.Empty<string>();
    public bool AutoApprove { get; init; } = true;
    public bool EnableULLBroadcast { get; init; } = true;
    public bool EnableComplianceValidation { get; init; } = true;
    public bool EnableAuditTrail { get; init; } = true;
    public Dictionary<string, object> Metadata { get; init; } = new();
    public DateTime CreatedAt { get; init; } = DateTime.UtcNow;
}

public record TreasuryAllocationRequest
{
    // PRODUCTION: ID generation requires real KoreID service integration
    // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
    public string TreasuryId { get; init; } = string.Empty;
    public string DestinationVaultId { get; init; } = string.Empty;
    public decimal Amount { get; init; }
    public string Currency { get; init; } = "USD";
    public string Purpose { get; init; } = string.Empty;
    public string[] AuthorizedSigners { get; init; } = Array.Empty<string>();
    public bool AutoApprove { get; init; } = true;
    public string NostroAccount { get; init; } = "INVESTEC-NOSTRO-MARJORIE-20B";
    public bool EnableEscrowPreservation { get; init; } = true;
    public Dictionary<string, object> AllocationMetadata { get; init; } = new();
}

public record MultiVaultTransferRequest
{
    // PRODUCTION: ID generation requires real KoreID service integration
    // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
    public string SourceTreasuryId { get; init; } = string.Empty;
    public VaultTransferInstruction[] TransferInstructions { get; init; } = Array.Empty<VaultTransferInstruction>();
    public string[] AuthorizedSigners { get; init; } = Array.Empty<string>();
    public bool AutoApprove { get; init; } = true;
    public bool ExecuteInParallel { get; init; } = true;
    public bool EnableAtomicExecution { get; init; } = true;
    public string SettlementMode { get; init; } = "T+0";
}

public record VaultTransferInstruction
{
    public string SourceVaultId { get; init; } = string.Empty;
    public string DestinationVaultId { get; init; } = string.Empty;
    public decimal Amount { get; init; }
    public string Currency { get; init; } = "USD";
    public string Purpose { get; init; } = string.Empty;
    public int Priority { get; init; } = 1;
}

public record LiquidityPoolManagementRequest
{
    // PRODUCTION: ID generation requires real KoreID service integration
    // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
    public string TreasuryId { get; init; } = string.Empty;
    public string PoolId { get; init; } = string.Empty;
    public string Operation { get; init; } = string.Empty;
    public decimal Amount { get; init; }
    public string Currency { get; init; } = "USD";
    public string[] AuthorizedSigners { get; init; } = Array.Empty<string>();
    public bool AutoApprove { get; init; } = true;
    public string RebalanceStrategy { get; init; } = "OPTIMAL";
    public Dictionary<string, decimal> TargetAllocations { get; init; } = new();
}

public record EscrowSettlementRequest
{
    // PRODUCTION: ID generation requires real KoreID service integration
    // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
    public string EscrowId { get; init; } = string.Empty;
    public string TreasuryId { get; init; } = string.Empty;
    public string SettlementType { get; init; } = "RELEASE";
    public decimal Amount { get; init; }
    public string Currency { get; init; } = "USD";
    public string[] AuthorizedSigners { get; init; } = Array.Empty<string>();
    public bool AutoApprove { get; init; } = true;
    public string BeneficiaryVaultId { get; init; } = string.Empty;
    public bool PreserveEscrowAccounts { get; init; } = true;
    public string[] PreservedAccountIds { get; init; } = new[] { "INVESTEC-NOSTRO-MARJORIE-ESCROW-20B", "BOC-ESCROW-MARJORIE-20B-USD" };
    public Dictionary<string, object> SettlementMetadata { get; init; } = new();
}

public record ReserveOperationRequest
{
    // PRODUCTION: ID generation requires real KoreID service integration
    // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
    public string TreasuryId { get; init; } = string.Empty;
    public string ReserveType { get; init; } = string.Empty;
    public string Operation { get; init; } = string.Empty;
    public decimal Amount { get; init; }
    public string Currency { get; init; } = "USD";
    public string[] AuthorizedSigners { get; init; } = Array.Empty<string>();
    public bool AutoApprove { get; init; } = true;
    public string Justification { get; init; } = string.Empty;
    public bool ValidateMinimumThresholds { get; init; } = true;
}

public record TreasuryReportGenerationRequest
{
    // PRODUCTION: ID generation requires real KoreID service integration
    // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
    public string TreasuryId { get; init; } = string.Empty;
    public string ReportType { get; init; } = "COMPREHENSIVE";
    public DateTime StartDate { get; init; } = DateTime.UtcNow.AddDays(-30);
    public DateTime EndDate { get; init; } = DateTime.UtcNow;
    public string[] IncludeSections { get; init; } = new[] { "BALANCES", "TRANSACTIONS", "COMPLIANCE", "LIQUIDITY", "ESCROW", "RESERVES" };
    public bool IncludePACS008 { get; init; } = true;
    public bool IncludeMT103 { get; init; } = true;
    public bool IncludeDeepLedgerTraces { get; init; } = true;
    public bool IncludeComplianceCertificates { get; init; } = true;
    public bool IncludeBlockchainAnchoring { get; init; } = true;
    public string OutputFormat { get; init; } = "PDF";
}

public record TreasuryComplianceValidationRequest
{
    // PRODUCTION: ID generation requires real KoreID service integration
    // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
    public string TreasuryId { get; init; } = string.Empty;
    public string[] ComplianceChecks { get; init; } = new[] { "BASEL_III", "AML", "KYC", "SANCTIONS", "FATF" };
    public bool ValidateReserveRatios { get; init; } = true;
    public bool ValidateLiquidityCoverage { get; init; } = true;
    public bool GenerateComplianceReport { get; init; } = true;
}

public record TreasurySyncRequest
{
    // PRODUCTION: ID generation requires real KoreID service integration
    // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
    public string TreasuryId { get; init; } = string.Empty;
    public string MasterVaultId { get; init; } = "KV-MASTER";
    public bool SyncBalances { get; init; } = true;
    public bool SyncTransactions { get; init; } = true;
    public bool SyncReserves { get; init; } = true;
    public bool BroadcastToAllVaults { get; init; } = true;
    public bool ReformPairings { get; init; } = true;
    public bool SyncLedgers { get; init; } = true;
}

public record ULLBroadcastRequest
{
    // PRODUCTION: ID generation requires real KoreID service integration
    // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
    public string TreasuryId { get; init; } = string.Empty;
    public string OperationId { get; init; } = string.Empty;
    public string OperationType { get; init; } = string.Empty;
    public decimal Amount { get; init; }
    public string Currency { get; init; } = "USD";
    public string[] BroadcastTargets { get; init; } = new[] { "ULL-GLOBAL-NETWORK", "VALIDATOR-NETWORK", "COMPLIANCE-MONITORING", "REGULATORY-AUTHORITIES", "BANKING-PARTNERS", "CBDC-INTEGRATIONS" };
    public Dictionary<string, object> BroadcastMetadata { get; init; } = new();
}

public record TreasuryHubOrchestrationResponse
{
    public string RequestId { get; init; } = string.Empty;
    public string OperationId { get; init; } = string.Empty;
    public bool Success { get; init; }
    public string Status { get; init; } = string.Empty;
    public string Message { get; init; } = string.Empty;
    public decimal ProcessedAmount { get; init; }
    public string Currency { get; init; } = "USD";
    public DateTime ProcessedAt { get; init; } = DateTime.UtcNow;
    public TimeSpan ProcessingTime { get; init; }
    public TreasuryOperationAuditTrail AuditTrail { get; init; } = new();
    public TreasuryComplianceResult ComplianceResult { get; init; } = new();
    public ULLBroadcastResult ULLBroadcastResult { get; init; } = new();
    public Dictionary<string, object> OperationDetails { get; init; } = new();
}

public record TreasuryOperationAuditTrail
{
    // PRODUCTION: ID generation requires real KoreID service integration
    // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
    public string OperationId { get; init; } = string.Empty;
    public string OperationType { get; init; } = string.Empty;
    public string InitiatedBy { get; init; } = string.Empty;
    public string[] ApprovedBy { get; init; } = Array.Empty<string>();
    public DateTime InitiatedAt { get; init; } = DateTime.UtcNow;
    public DateTime? CompletedAt { get; init; }
    public string Status { get; init; } = string.Empty;
    public string IntegrityHash { get; init; } = string.Empty;
    public string BlockchainAnchorHash { get; init; } = string.Empty;
    public Dictionary<string, object> AuditMetadata { get; init; } = new();
}

public record TreasuryComplianceResult
{
    public bool IsCompliant { get; init; }
    public double ComplianceScore { get; init; }
    public string[] PassedChecks { get; init; } = Array.Empty<string>();
    public string[] FailedChecks { get; init; } = Array.Empty<string>();
    public string[] Warnings { get; init; } = Array.Empty<string>();
    public string[] Recommendations { get; init; } = Array.Empty<string>();
    public DateTime ValidatedAt { get; init; } = DateTime.UtcNow;
}

public record ULLBroadcastResult
{
    public bool Success { get; init; }
    public string BroadcastId { get; init; } = string.Empty;
    public string[] SuccessfulTargets { get; init; } = Array.Empty<string>();
    public string[] FailedTargets { get; init; } = Array.Empty<string>();
    public DateTime BroadcastAt { get; init; } = DateTime.UtcNow;
    public Dictionary<string, object> BroadcastDetails { get; init; } = new();
}

public record TreasuryHubBalanceResponse
{
    public bool Success { get; init; }
    public string TreasuryId { get; init; } = string.Empty;
    public decimal TotalBalance { get; init; }
    public decimal AvailableBalance { get; init; }
    public decimal ReservedBalance { get; init; }
    public decimal EscrowBalance { get; init; }
    public decimal LiquidityPoolBalance { get; init; }
    public string Currency { get; init; } = "USD";
    public Dictionary<string, decimal> BalancesByVault { get; init; } = new();
    public Dictionary<string, decimal> BalancesByReserveType { get; init; } = new();
    public Dictionary<string, decimal> BalancesByCurrency { get; init; } = new();
    public EscrowPreservationStatus EscrowPreservation { get; init; } = new();
    public DateTime AsOf { get; init; } = DateTime.UtcNow;
}

public record EscrowPreservationStatus
{
    public decimal InvestecEscrowBalance { get; init; }
    public decimal BOCEscrowBalance { get; init; }
    public decimal TotalPreservedBalance { get; init; }
    public string[] PreservedAccounts { get; init; } = Array.Empty<string>();
    public bool IsPreservationMaintained { get; init; }
}

public record TreasuryHubHealthResponse
{
    public bool IsHealthy { get; init; }
    public string Version { get; init; } = "7.7.7";
    public string Status { get; init; } = string.Empty;
    public Dictionary<string, ServiceHealthStatus> ServiceStatuses { get; init; } = new();
    public Dictionary<string, double> PerformanceMetrics { get; init; } = new();
    public DateTime CheckedAt { get; init; } = DateTime.UtcNow;
}

public record ServiceHealthStatus
{
    public string ServiceName { get; init; } = string.Empty;
    public bool IsHealthy { get; init; }
    public string Status { get; init; } = string.Empty;
    public double ResponseTimeMs { get; init; }
    public DateTime LastChecked { get; init; } = DateTime.UtcNow;
}
