namespace KoreVault.Master.Services;

// ─────────────────────────────────────────────────────────────────────────────
// KoreVault.Master — Sovereign master vault orchestrator
// Manages cross-vault arbitrage, SWIFT MT103 processing, quantum key rotation,
// multi-vault coordination, yield distribution, and reserve rebalancing.
// ─────────────────────────────────────────────────────────────────────────────

public interface IKoreVaultMasterOrchestrationService
{
    // ── Vault Orchestration ───────────────────────────────────────────────────
    Task<VaultOrchestrationResultDto> RegisterVaultAsync(RegisterVaultRequestDto request, CancellationToken ct = default);
    Task<VaultOrchestrationResultDto> DeregisterVaultAsync(string vaultId, string lickSignature, string reason, CancellationToken ct = default);
    Task<VaultRegistryDto> GetVaultRegistryAsync(CancellationToken ct = default);
    Task<VaultInfoDto?> GetVaultAsync(string vaultId, CancellationToken ct = default);
    Task<IEnumerable<VaultInfoDto>> GetVaultsByTypeAsync(string vaultType, CancellationToken ct = default);

    // ── Cross-Vault Operations ────────────────────────────────────────────────
    Task<CrossVaultResultDto> TransferBetweenVaultsAsync(CrossVaultTransferRequestDto request, CancellationToken ct = default);
    Task<ArbitrageResultDto> ExecuteCrossVaultArbitrageAsync(ArbitrageRequestDto request, CancellationToken ct = default);
    Task<RebalancingResultDto> RebalanceReservesAsync(RebalancingRequestDto request, CancellationToken ct = default);
    Task<ConsolidationResultDto> ConsolidateVaultPositionsAsync(string currency, string lickSignature, string correlationId, CancellationToken ct = default);

    // ── SWIFT MT103 Processing ────────────────────────────────────────────────
    Task<SwiftResultDto> ProcessSwiftMT103Async(SwiftMT103RequestDto request, CancellationToken ct = default);
    Task<SwiftResultDto> ProcessSwiftMT202Async(SwiftMT202RequestDto request, CancellationToken ct = default);
    Task<SwiftStatusDto?> GetSwiftMessageStatusAsync(string swiftRef, CancellationToken ct = default);
    Task<IEnumerable<SwiftStatusDto>> GetPendingSwiftMessagesAsync(CancellationToken ct = default);

    // ── Quantum Key Rotation ──────────────────────────────────────────────────
    Task<KeyRotationResultDto> RotateVaultKeysAsync(string vaultId, string authorityLickSignature, CancellationToken ct = default);
    Task<KeyRotationResultDto> ScheduleKeyRotationAsync(string vaultId, DateTime scheduledAt, string authorityLickSignature, CancellationToken ct = default);
    Task<KeyRotationStatusDto> GetKeyRotationStatusAsync(string vaultId, CancellationToken ct = default);
    Task<IEnumerable<KeyRotationHistoryDto>> GetKeyRotationHistoryAsync(string vaultId, int limit = 20, CancellationToken ct = default);

    // ── Master Reserve Management ─────────────────────────────────────────────
    Task<MasterReserveDto> GetMasterReservePositionAsync(string currency, CancellationToken ct = default);
    Task<IEnumerable<MasterReserveDto>> GetAllMasterReservePositionsAsync(CancellationToken ct = default);
    Task<YieldDistributionResultDto> DistributeYieldAsync(YieldDistributionRequestDto request, CancellationToken ct = default);
    Task<MasterReportDto> GenerateMasterVaultReportAsync(DateTime date, CancellationToken ct = default);
}

// ── Request DTOs ──────────────────────────────────────────────────────────────
public record RegisterVaultRequestDto(
    string VaultName,
    string VaultType,
    string Custodian,
    string JurisdictionCode,
    string LickSignature,
    string CorrelationId,
    Dictionary<string, string>? Metadata = null);

public record CrossVaultTransferRequestDto(
    string SourceVaultId,
    string DestinationVaultId,
    decimal Amount,
    string Currency,
    string LickSignature,
    string CorrelationId,
    string? Reference = null);

public record ArbitrageRequestDto(
    string SourceVaultId,
    string DestinationVaultId,
    decimal Amount,
    string Currency,
    decimal MinimumSpread,
    string LickSignature,
    string CorrelationId);

public record RebalancingRequestDto(
    IEnumerable<string> VaultIds,
    string Currency,
    decimal TargetAllocationPercent,
    string LickSignature,
    string CorrelationId,
    string Strategy = "ProRata");

public record SwiftMT103RequestDto(
    string SenderBic,
    string ReceiverBic,
    decimal Amount,
    string Currency,
    string ValueDate,
    string OrderingCustomer,
    string BeneficiaryCustomer,
    string? RemittanceInfo,
    string LickSignature,
    string CorrelationId);

public record SwiftMT202RequestDto(
    string SenderBic,
    string ReceiverBic,
    decimal Amount,
    string Currency,
    string ValueDate,
    string RelatedRef,
    string LickSignature,
    string CorrelationId);

public record YieldDistributionRequestDto(
    IEnumerable<string> VaultIds,
    DateTime PeriodStart,
    DateTime PeriodEnd,
    decimal TotalYield,
    string Currency,
    string LickSignature,
    string CorrelationId);

// ── Result/Info DTOs ──────────────────────────────────────────────────────────
public record VaultOrchestrationResultDto(
    bool Success,
    string VaultId,
    string Status,
    DateTime Timestamp,
    string? ErrorMessage);

public record VaultRegistryDto(
    int TotalVaults,
    int ActiveVaults,
    IEnumerable<VaultInfoDto> Vaults,
    DateTime AsOf);

public record VaultInfoDto(
    string VaultId,
    string VaultName,
    string VaultType,
    string Custodian,
    string JurisdictionCode,
    string Status,
    decimal TotalAssets,
    string PrimaryCurrency,
    DateTime RegisteredAt,
    DateTime LastKeyRotation);

public record CrossVaultResultDto(
    bool Success,
    string TransferId,
    string SourceVaultId,
    string DestinationVaultId,
    decimal Amount,
    string Currency,
    string Status,
    DateTime Timestamp,
    string? ErrorMessage);

public record ArbitrageResultDto(
    bool Success,
    string ArbitrageId,
    decimal ArbitrageAmount,
    decimal SpreadCaptured,
    decimal NetProfit,
    string Currency,
    DateTime Timestamp,
    string? ErrorMessage);

public record RebalancingResultDto(
    bool Success,
    string RebalancingId,
    int VaultsAdjusted,
    decimal TotalTransferred,
    string Currency,
    IEnumerable<string> AdjustedVaultIds,
    DateTime Timestamp,
    string? ErrorMessage);

public record ConsolidationResultDto(
    bool Success,
    string ConsolidationId,
    int VaultsConsolidated,
    decimal TotalConsolidated,
    string Currency,
    DateTime Timestamp,
    string? ErrorMessage);

public record SwiftResultDto(
    bool Success,
    string SwiftRef,
    string MessageType,
    string Status,
    decimal Amount,
    string Currency,
    DateTime Timestamp,
    string? ErrorMessage);

public record SwiftStatusDto(
    string SwiftRef,
    string MessageType,
    string Status,
    string? GpiStatus,
    DateTime SentAt,
    DateTime? ConfirmedAt,
    decimal Amount,
    string Currency);

public record KeyRotationResultDto(
    bool Success,
    string VaultId,
    string NewKeyId,
    string OldKeyId,
    DateTime RotatedAt,
    string? ErrorMessage);

public record KeyRotationStatusDto(
    string VaultId,
    string CurrentKeyId,
    DateTime LastRotatedAt,
    DateTime? NextScheduledRotation,
    bool IsRotationDue,
    string Status);

public record KeyRotationHistoryDto(
    string VaultId,
    string KeyId,
    string PreviousKeyId,
    DateTime RotatedAt,
    string RotatedBy,
    string Reason);

public record MasterReserveDto(
    string Currency,
    decimal TotalReserve,
    decimal AllocatedReserve,
    decimal UnallocatedReserve,
    decimal YieldEarned,
    DateTime AsOf,
    IEnumerable<VaultAllocationDto> VaultAllocations);

public record VaultAllocationDto(
    string VaultId,
    string VaultName,
    decimal AllocationAmount,
    decimal AllocationPercent,
    string Currency);

public record YieldDistributionResultDto(
    bool Success,
    string DistributionId,
    decimal TotalDistributed,
    string Currency,
    int VaultsDistributedTo,
    IEnumerable<VaultYieldDto> Distributions,
    DateTime Timestamp,
    string? ErrorMessage);

public record VaultYieldDto(
    string VaultId,
    decimal YieldAmount,
    decimal YieldPercent,
    string Currency);

public record MasterReportDto(
    DateTime Date,
    int TotalVaults,
    decimal TotalAssetsUnderManagement,
    decimal TotalYieldEarned,
    int SwiftMessagesProcessed,
    int KeyRotationsPerformed,
    int CrossVaultTransfers,
    DateTime GeneratedAt);
