namespace KoreVault.Module.Services;

public interface IKoreVaultService
{
    // Vault Operations
    Task<VaultOperationResultDto> CreateVaultAsync(CreateVaultRequestDto request, CancellationToken cancellationToken = default);
    Task<VaultOperationResultDto> UpdateVaultAsync(UpdateVaultRequestDto request, CancellationToken cancellationToken = default);
    Task<VaultOperationResultDto> LockVaultAsync(string vaultId, string reason, string[] authorizedSigners, CancellationToken cancellationToken = default);
    Task<VaultOperationResultDto> UnlockVaultAsync(string vaultId, string[] authorizedSigners, CancellationToken cancellationToken = default);
    
    // Balance Operations
    Task<VaultBalanceResultDto> GetVaultBalanceAsync(string vaultId, CancellationToken cancellationToken = default);
    Task<VaultBalanceResultDto> GetAggregatedBalanceAsync(string[] vaultIds, CancellationToken cancellationToken = default);
    Task<VaultOperationResultDto> TransferBetweenVaultsAsync(VaultTransferRequestDto request, CancellationToken cancellationToken = default);
    
    // Multi-Signature Operations
    Task<MultiSigResultDto> InitiateMultiSigOperationAsync(MultiSigRequestDto request, CancellationToken cancellationToken = default);
    Task<MultiSigResultDto> AddSignatureAsync(string operationId, string signerId, string signature, CancellationToken cancellationToken = default);
    Task<MultiSigResultDto> ExecuteMultiSigOperationAsync(string operationId, CancellationToken cancellationToken = default);
    
    // Compliance & Audit
    Task<VaultComplianceResultDto> ValidateVaultComplianceAsync(string vaultId, CancellationToken cancellationToken = default);
    Task<VaultAuditResultDto> GetVaultAuditTrailAsync(string vaultId, DateTime startDate, DateTime endDate, CancellationToken cancellationToken = default);
    
    // Health
    Task<HealthCheckResultDto> GetHealthAsync();
}

// Request Models
public record CreateVaultRequestDto(
    string VaultName,
    string VaultType,
    string Currency,
    decimal InitialBalance,
    string OwnerId,
    int RequiredSignatures,
    string[] AuthorizedSigners,
    Dictionary<string, string> Metadata
);

public record UpdateVaultRequestDto(
    string VaultId,
    string? VaultName,
    int? RequiredSignatures,
    string[]? AuthorizedSigners,
    Dictionary<string, string>? Metadata
);

public record VaultTransferRequestDto(
    string SourceVaultId,
    string DestinationVaultId,
    decimal Amount,
    string Currency,
    string Purpose,
    string[] AuthorizedSigners
);

public record MultiSigRequestDto(
    string VaultId,
    string OperationType,
    decimal? Amount,
    string? Currency,
    string? DestinationVaultId,
    int RequiredSignatures,
    string[] AuthorizedSigners,
    Dictionary<string, object> OperationData
);

// Response Models
public record VaultOperationResultDto(
    bool Success,
    string OperationId,
    string VaultId,
    string Message,
    DateTime ProcessedAt,
    Dictionary<string, object> Details
);

public record VaultBalanceResultDto(
    bool Success,
    string VaultId,
    decimal TotalBalance,
    decimal AvailableBalance,
    decimal LockedBalance,
    decimal PendingBalance,
    string Currency,
    Dictionary<string, decimal> BalancesByAsset,
    DateTime AsOf
);

public record MultiSigResultDto(
    bool Success,
    string OperationId,
    string Status,
    int RequiredSignatures,
    int CollectedSignatures,
    string[] PendingSigners,
    string Message,
    DateTime UpdatedAt
);

public record VaultComplianceResultDto(
    bool IsCompliant,
    string VaultId,
    double ComplianceScore,
    string[] PassedChecks,
    string[] FailedChecks,
    string[] Warnings,
    DateTime CheckedAt
);

public record VaultAuditResultDto(
    bool Success,
    string VaultId,
    VaultAuditEntryDto[] Entries,
    int TotalEntries,
    DateTime StartDate,
    DateTime EndDate
);

public record VaultAuditEntryDto(
    string EntryId,
    string OperationType,
    string PerformedBy,
    decimal? Amount,
    string? Currency,
    string Description,
    DateTime Timestamp,
    Dictionary<string, object> Details
);

public record HealthCheckResultDto(bool IsHealthy, string Version, DateTime Timestamp);
