namespace KoreNet.Governance.Providers;

/// <summary>
/// Provides liquidity data for governance evaluations.
/// Backed by PostgreSQL and/or vault tables.
/// </summary>
public interface ILiquidityProvider
{
    Task<decimal> GetAvailableLiquidityAsync(string vaultId, string currency, CancellationToken ct = default);
    Task<decimal> GetLiquidityCoverageRatioAsync(string currency, CancellationToken ct = default);
    Task<decimal> GetLiquidityPoolBalanceAsync(string poolId, string currency, CancellationToken ct = default);
    Task<bool> IsLiquidityBandWithinThresholdAsync(string currency, decimal amount, CancellationToken ct = default);
}

/// <summary>
/// Provides reserve data for governance evaluations.
/// </summary>
public interface IReserveProvider
{
    Task<decimal> GetReserveBalanceAsync(string reservePoolId, string currency, CancellationToken ct = default);
    Task<decimal> GetReserveRatioAsync(string currency, CancellationToken ct = default);
    Task<bool> IsReserveBackingIntactAsync(string vaultId, string currency, CancellationToken ct = default);
    Task<decimal> GetCollateralValueAsync(string collateralVaultId, string currency, CancellationToken ct = default);
}

/// <summary>
/// Provides treasury rules and policy data.
/// </summary>
public interface ITreasuryRulesProvider
{
    Task<bool> IsWithinTreasuryPolicyAsync(string operationType, string currency, decimal amount, CancellationToken ct = default);
    Task<decimal> GetTreasuryLimitAsync(string operationType, string currency, CancellationToken ct = default);
    Task<bool> IsStrategicCapitalUseAlignedAsync(string operationType, string currency, decimal amount, CancellationToken ct = default);
}

/// <summary>
/// Provides corridor policy data.
/// </summary>
public interface ICorridorPolicyProvider
{
    Task<bool> IsCorridorEligibleAsync(string corridorCode, string currency, CancellationToken ct = default);
    Task<bool> IsCorridorPausedAsync(string corridorCode, CancellationToken ct = default);
    Task<bool> IsCorridorProtectedAsync(string corridorCode, CancellationToken ct = default);
    Task<decimal> GetCorridorLimitAsync(string corridorCode, string currency, CancellationToken ct = default);
}

/// <summary>
/// Provides sanctions and compliance screening data.
/// </summary>
public interface ISanctionsComplianceProvider
{
    Task<bool> IsCounterpartySanctionedAsync(string? counterpartyId, string? counterpartyBic, string? counterpartyCountry, CancellationToken ct = default);
    Task<bool> IsCorridorProhibitedAsync(string? corridorCode, CancellationToken ct = default);
    Task<decimal> GetAmlRiskScoreAsync(string? counterpartyId, string? koreId, CancellationToken ct = default);
    Task<bool> IsOnWatchlistAsync(string? counterpartyId, string? counterpartyName, CancellationToken ct = default);
}

/// <summary>
/// Provides counterparty exposure data.
/// </summary>
public interface IExposureProvider
{
    Task<decimal> GetCounterpartyExposureAsync(string counterpartyId, string currency, CancellationToken ct = default);
    Task<decimal> GetCounterpartyExposureLimitAsync(string counterpartyId, string currency, CancellationToken ct = default);
    Task<decimal> GetSystemicExposureAsync(string currency, CancellationToken ct = default);
    Task<decimal> GetSystemicExposureLimitAsync(string currency, CancellationToken ct = default);
    Task<decimal> GetCapitalAdequacyRatioAsync(string currency, CancellationToken ct = default);
    Task<decimal> GetCreditLineAvailableAsync(string counterpartyId, string currency, CancellationToken ct = default);
    Task<decimal> GetCreditLineLimitAsync(string counterpartyId, string currency, CancellationToken ct = default);
}

/// <summary>
/// Provides ledger integrity and settlement state data.
/// </summary>
public interface ILedgerIntegrityProvider
{
    Task<bool> IsLedgerCoherentAsync(string ledgerId, CancellationToken ct = default);
    Task<bool> HasDuplicateSettlementAttemptAsync(string transactionId, string? uetr, CancellationToken ct = default);
    Task<bool> IsSettlementStateConsistentAsync(string transactionId, CancellationToken ct = default);
    Task<bool> HasContradictoryStateAsync(string transactionId, CancellationToken ct = default);
    Task<bool> IsReentrantExecutionAsync(string transactionId, string idempotencyKey, CancellationToken ct = default);
    Task<string> GetSettlementStatusAsync(string transactionId, CancellationToken ct = default);
}

/// <summary>
/// Provides settlement risk data.
/// </summary>
public interface ISettlementRiskProvider
{
    Task<decimal> GetSettlementRiskScoreAsync(string settlementMethod, string currency, decimal amount, CancellationToken ct = default);
    Task<bool> IsSettlementMethodSupportedAsync(string settlementMethod, string corridorCode, CancellationToken ct = default);
    Task<decimal> GetFinalSettlementIntegrityScoreAsync(string transactionId, CancellationToken ct = default);
}
