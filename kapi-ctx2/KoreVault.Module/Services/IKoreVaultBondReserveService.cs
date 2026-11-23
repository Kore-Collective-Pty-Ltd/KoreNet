namespace KoreVault.Module.Services;

/// <summary>
/// Sovereign bond reserve management for KoreVault.
/// Manages gold, bullion, green bond, and asset-backed reserve allocations
/// within the vault with full LICK-verified audit trail.
/// </summary>
public interface IKoreVaultBondReserveService
{
    // Reserve Allocation
    Task<BondReserveResultDto> AllocateBondReserveAsync(AllocateBondReserveRequestDto request, CancellationToken cancellationToken = default);
    Task<BondReserveResultDto> ReleaseBondReserveAsync(string reserveId, string authorizedBy, string reason, CancellationToken cancellationToken = default);
    Task<BondReserveBalanceDto> GetReserveBalanceAsync(string vaultId, string? assetClass = null, CancellationToken cancellationToken = default);
    Task<BondReserveResultDto> RebalanceReservesAsync(string vaultId, RebalanceRequestDto request, CancellationToken cancellationToken = default);

    // Bond Issuance & Lifecycle
    Task<BondIssuanceResultDto> IssueBondAsync(BondIssuanceRequestDto request, CancellationToken cancellationToken = default);
    Task<BondIssuanceResultDto> MaturitySettleAsync(string bondId, CancellationToken cancellationToken = default);
    Task<BondIssuanceResultDto> CouponPaymentAsync(string bondId, decimal couponAmount, string currency, CancellationToken cancellationToken = default);
    Task<BondLifecycleDto> GetBondLifecycleAsync(string bondId, CancellationToken cancellationToken = default);

    // Collateral Management
    Task<CollateralResultDto> PledgeCollateralAsync(PledgeCollateralRequestDto request, CancellationToken cancellationToken = default);
    Task<CollateralResultDto> ReleaseCollateralAsync(string collateralId, string[] authorizedSigners, CancellationToken cancellationToken = default);
    Task<CollateralResultDto> GetCollateralStatusAsync(string vaultId, CancellationToken cancellationToken = default);

    // Compliance & Reporting
    Task<ReserveComplianceResultDto> ValidateReserveRatioAsync(string vaultId, CancellationToken cancellationToken = default);
    Task<ReserveReportDto> GenerateReserveReportAsync(string vaultId, DateTime from, DateTime to, CancellationToken cancellationToken = default);
}

/// <summary>
/// Vault ledger policy enforcement — zero-tolerance for balance drift.
/// </summary>
public interface IVaultLedgerPolicyService
{
    Task<PolicyCheckResultDto> EnforceLedgerPolicyAsync(string vaultId, string operationType, decimal amount, CancellationToken cancellationToken = default);
    Task<PolicyCheckResultDto> ValidateDoubleEntryAsync(string debitVaultId, string creditVaultId, decimal amount, string currency, CancellationToken cancellationToken = default);
    Task<PolicyCheckResultDto> CheckSanctionsAsync(string vaultId, string counterpartyId, CancellationToken cancellationToken = default);
    Task<PolicyCheckResultDto> CheckVelocityLimitsAsync(string vaultId, decimal amount, string currency, CancellationToken cancellationToken = default);
    Task<PolicyRuleSetDto> GetActivePoliciesAsync(string vaultId, CancellationToken cancellationToken = default);
}

// ── DTOs ──────────────────────────────────────────────────────────────────────

public record AllocateBondReserveRequestDto(
    string VaultId,
    string AssetClass,        // GREEN_BOND, GOLD, BULLION, CARBON, TREASURY, SOVEREIGN
    decimal Amount,
    string Currency,
    string IssuerId,
    string? Isin,
    DateTime? MaturityDate,
    decimal? CouponRate,
    string[] AuthorizedSigners,
    string CorrelationId
);

public record RebalanceRequestDto(
    Dictionary<string, decimal> TargetAllocation,
    string RebalanceReason,
    string[] AuthorizedSigners
);

public record BondIssuanceRequestDto(
    string VaultId,
    string BondType,          // GREEN, SOVEREIGN, CORPORATE, MUNICIPAL, SUSTAINABILITY
    decimal FaceValue,
    string Currency,
    decimal CouponRate,
    DateTime MaturityDate,
    string IssuerKoreId,
    string? Isin,
    int? RequiredSignatures,
    string[] AuthorizedSigners,
    Dictionary<string, string> Metadata
);

public record PledgeCollateralRequestDto(
    string VaultId,
    string CollateralType,
    decimal CollateralValue,
    string Currency,
    string BeneficiaryId,
    DateTime ExpiryDate,
    string[] AuthorizedSigners
);

public record BondReserveResultDto(bool Success, string ReserveId, string VaultId, string Status, string Message, DateTime ProcessedAt, Dictionary<string, object> Details);
public record BondReserveBalanceDto(string VaultId, decimal TotalReserveValue, string Currency, Dictionary<string, decimal> ByAssetClass, decimal ReserveRatio, DateTime AsOf);
public record BondIssuanceResultDto(bool Success, string BondId, string? Isin, string Status, string Message, DateTime IssuedAt, Dictionary<string, object> Details);
public record BondLifecycleDto(string BondId, string Status, decimal FaceValue, string Currency, DateTime IssuanceDate, DateTime MaturityDate, decimal AccruedCoupon, string[] Events);
public record CollateralResultDto(bool Success, string CollateralId, string Status, decimal CollateralValue, string Currency, DateTime ExpiryDate, string Message);
public record ReserveComplianceResultDto(bool IsCompliant, string VaultId, decimal RequiredRatio, decimal ActualRatio, string[] Breaches, string[] Warnings, DateTime CheckedAt);
public record ReserveReportDto(string VaultId, DateTime From, DateTime To, decimal OpeningBalance, decimal ClosingBalance, BondReserveTransactionDto[] Transactions, decimal NetChange);
public record BondReserveTransactionDto(string TxId, string Type, decimal Amount, string Currency, string AssetClass, DateTime Timestamp, string Description);
public record PolicyCheckResultDto(bool Passed, string PolicyId, string Decision, string Reason, string[] ViolatedRules, string[] Warnings, DateTime CheckedAt);
public record PolicyRuleSetDto(string VaultId, PolicyRuleDto[] Rules, DateTime EffectiveFrom, DateTime? EffectiveTo);
public record PolicyRuleDto(string RuleId, string RuleType, string Description, bool IsActive, Dictionary<string, object> Parameters);
