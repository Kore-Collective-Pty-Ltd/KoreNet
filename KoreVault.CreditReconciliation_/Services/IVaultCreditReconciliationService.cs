namespace KoreVault.CreditReconciliation.Services;

// ─────────────────────────────────────────────────────────────────────────────
// KoreVault.CreditReconciliation — Sovereign credit and vault reconciliation
// Handles credit line management, vault balance reconciliation, blockchain
// state sync, KoreID integration, and automated exception resolution.
// ─────────────────────────────────────────────────────────────────────────────

public interface IVaultCreditReconciliationService
{
    // ── Credit Processing ─────────────────────────────────────────────────────
    Task<CreditResultDto> IssueCreditAsync(IssueCreditRequestDto request, CancellationToken ct = default);
    Task<CreditResultDto> RepaymentAsync(RepaymentRequestDto request, CancellationToken ct = default);
    Task<CreditResultDto> WriteOffCreditAsync(string creditId, string lickSignature, string reason, CancellationToken ct = default);
    Task<CreditResultDto> ExtendCreditLineAsync(string creditId, decimal additionalAmount, string lickSignature, CancellationToken ct = default);
    Task<CreditInfoDto?> GetCreditAsync(string creditId, CancellationToken ct = default);
    Task<IEnumerable<CreditInfoDto>> GetActiveCreditsByVaultAsync(string vaultId, CancellationToken ct = default);

    // ── Reconciliation ────────────────────────────────────────────────────────
    Task<ReconciliationResultDto> RunVaultReconciliationAsync(RunReconRequestDto request, CancellationToken ct = default);
    Task<ReconciliationResultDto> RunDailyReconciliationAsync(DateTime date, string lickSignature, CancellationToken ct = default);
    Task<ReconciliationStatusDto> GetReconciliationStatusAsync(string reconId, CancellationToken ct = default);
    Task<IEnumerable<ReconciliationItemDto>> GetUnmatchedItemsAsync(string reconId, CancellationToken ct = default);
    Task<ReconResolutionResultDto> ResolveUnmatchedItemAsync(string reconId, string itemId, string resolution, string lickSignature, CancellationToken ct = default);

    // ── Blockchain Sync Verification ──────────────────────────────────────────
    Task<BlockchainSyncStatusDto> GetBlockchainSyncStatusAsync(string vaultId, CancellationToken ct = default);
    Task<BlockchainSyncResultDto> SyncVaultWithBlockchainAsync(string vaultId, string lickSignature, CancellationToken ct = default);
    Task<IEnumerable<BlockchainDiscrepancyDto>> GetBlockchainDiscrepanciesAsync(string vaultId, CancellationToken ct = default);
    Task<bool> VerifyOnChainBalanceAsync(string vaultId, string chain, string address, CancellationToken ct = default);

    // ── KoreID Integration ────────────────────────────────────────────────────
    Task<KoreIdLinkResultDto> LinkKoreIdToVaultAsync(string vaultId, string koreId, string lickSignature, CancellationToken ct = default);
    Task<KoreIdVerificationDto> VerifyKoreIdOwnershipAsync(string vaultId, string koreId, CancellationToken ct = default);
    Task<IEnumerable<string>> GetVaultsByKoreIdAsync(string koreId, CancellationToken ct = default);

    // ── Audit ─────────────────────────────────────────────────────────────────
    Task<IEnumerable<CreditAuditEventDto>> GetCreditAuditTrailAsync(string creditId, CancellationToken ct = default);
    Task<IEnumerable<ReconciliationAuditEventDto>> GetReconAuditTrailAsync(string reconId, CancellationToken ct = default);
    Task<VaultReconciliationReportDto> GenerateReconReportAsync(DateTime date, string vaultId, CancellationToken ct = default);
}

// ── Request DTOs ──────────────────────────────────────────────────────────────
public record IssueCreditRequestDto(
    string VaultId,
    string BeneficiaryKoreId,
    decimal CreditLimit,
    string Currency,
    decimal InterestRate,
    int TermDays,
    string LickSignature,
    string CorrelationId,
    string? CollateralRef = null);

public record RepaymentRequestDto(
    string CreditId,
    decimal Amount,
    string Currency,
    string PaymentRef,
    string LickSignature,
    string CorrelationId);

public record RunReconRequestDto(
    string VaultId,
    DateTime PeriodStart,
    DateTime PeriodEnd,
    string LickSignature,
    string CorrelationId,
    bool IncludeBlockchain = true,
    bool AutoResolve = false);

// ── Result/Info DTOs ──────────────────────────────────────────────────────────
public record CreditResultDto(
    bool Success,
    string CreditId,
    string Status,
    decimal Amount,
    string Currency,
    DateTime Timestamp,
    string? ErrorCode,
    string? ErrorMessage);

public record CreditInfoDto(
    string CreditId,
    string VaultId,
    string BeneficiaryKoreId,
    decimal CreditLimit,
    decimal OutstandingBalance,
    decimal AvailableCredit,
    string Currency,
    decimal InterestRate,
    string Status,
    DateTime IssuedAt,
    DateTime ExpiresAt,
    DateTime? PaidOffAt,
    string CorrelationId);

public record ReconciliationResultDto(
    bool Success,
    string ReconId,
    string Status,
    int TotalItems,
    int MatchedItems,
    int UnmatchedItems,
    decimal TotalMatchedValue,
    decimal TotalUnmatchedValue,
    string Currency,
    DateTime Timestamp,
    string? ErrorMessage);

public record ReconciliationStatusDto(
    string ReconId,
    string VaultId,
    string Status,
    int Progress,
    int TotalItems,
    int ProcessedItems,
    int MatchedItems,
    int UnmatchedItems,
    DateTime StartedAt,
    DateTime? CompletedAt);

public record ReconciliationItemDto(
    string ItemId,
    string ReconId,
    string ItemType,
    string Source,
    decimal Amount,
    string Currency,
    string Status,
    string? DiscrepancyDescription,
    DateTime Timestamp);

public record ReconResolutionResultDto(
    bool Success,
    string ReconId,
    string ItemId,
    string Resolution,
    DateTime ResolvedAt,
    string? ErrorMessage);

public record BlockchainSyncStatusDto(
    string VaultId,
    bool IsSynced,
    long LastSyncedBlock,
    DateTime LastSyncedAt,
    int PendingTransactions,
    IEnumerable<string> SupportedChains,
    Dictionary<string, long> ChainBlockHeights);

public record BlockchainSyncResultDto(
    bool Success,
    string VaultId,
    int TransactionsSynced,
    int DiscrepanciesFound,
    int DiscrepanciesResolved,
    DateTime SyncedAt,
    string? ErrorMessage);

public record BlockchainDiscrepancyDto(
    string VaultId,
    string Chain,
    string TxHash,
    string DiscrepancyType,
    decimal ExpectedAmount,
    decimal ActualAmount,
    string Currency,
    DateTime Detected,
    string Status);

public record KoreIdLinkResultDto(
    bool Success,
    string VaultId,
    string KoreId,
    string LinkId,
    DateTime LinkedAt,
    string? ErrorMessage);

public record KoreIdVerificationDto(
    string VaultId,
    string KoreId,
    bool IsVerified,
    string TrustScore,
    DateTime VerifiedAt,
    string? FailReason);

public record CreditAuditEventDto(
    string CreditId,
    string EventType,
    string Actor,
    decimal Amount,
    string Currency,
    string Description,
    DateTime Timestamp,
    string LickHash);

public record ReconciliationAuditEventDto(
    string ReconId,
    string EventType,
    string Actor,
    string Description,
    DateTime Timestamp);

public record VaultReconciliationReportDto(
    string VaultId,
    DateTime Date,
    int TotalTransactions,
    int MatchedTransactions,
    int UnmatchedTransactions,
    decimal TotalValue,
    decimal MatchedValue,
    decimal UnmatchedValue,
    string Currency,
    decimal ReconciliationRate,
    DateTime GeneratedAt);
