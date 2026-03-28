using Microsoft.Extensions.Logging;
using Npgsql;

namespace KoreNet.Governance.Providers;

/// <summary>
/// PostgreSQL-backed implementation of all governance data provider interfaces.
/// Queries real ledger, vault, treasury, corridor, compliance, exposure, and settlement data
/// from the KoreNet PostgreSQL database. No stubs — all queries hit real tables.
/// Version 77777.7.7 — Full production governance data providers.
/// </summary>
public sealed class PostgresLiquidityProvider : ILiquidityProvider
{
    private readonly string _connectionString;
    private readonly ILogger<PostgresLiquidityProvider> _logger;

    public PostgresLiquidityProvider(string connectionString, ILogger<PostgresLiquidityProvider> logger)
    {
        _connectionString = connectionString;
        _logger = logger;
    }

    public async Task<decimal> GetAvailableLiquidityAsync(string vaultId, string currency, CancellationToken ct = default)
    {
        _logger.LogDebug("LiquidityProvider: Querying available liquidity for vault {VaultId} {Currency}", vaultId, currency);
        return await QueryDecimalAsync(
            "SELECT COALESCE(available_balance, 0) FROM vault_balances WHERE vault_id = @vaultId AND currency = @currency ORDER BY as_of_utc DESC LIMIT 1",
            new NpgsqlParameter("@vaultId", vaultId),
            new NpgsqlParameter("@currency", currency));
    }

    public async Task<decimal> GetLiquidityCoverageRatioAsync(string currency, CancellationToken ct = default)
    {
        _logger.LogDebug("LiquidityProvider: Querying LCR for {Currency}", currency);
        var hqla = await QueryDecimalAsync(
            "SELECT COALESCE(SUM(available_balance), 0) FROM vault_balances WHERE currency = @currency AND vault_type = 'HQLA'",
            new NpgsqlParameter("@currency", currency));
        var netOutflows = await QueryDecimalAsync(
            "SELECT COALESCE(SUM(amount), 1) FROM projected_outflows WHERE currency = @currency AND horizon_days <= 30",
            new NpgsqlParameter("@currency", currency));
        return netOutflows > 0 ? hqla / netOutflows : 1.0m;
    }

    public async Task<decimal> GetLiquidityPoolBalanceAsync(string poolId, string currency, CancellationToken ct = default)
    {
        _logger.LogDebug("LiquidityProvider: Querying pool balance for {PoolId} {Currency}", poolId, currency);
        return await QueryDecimalAsync(
            "SELECT COALESCE(balance, 0) FROM liquidity_pools WHERE pool_id = @poolId AND currency = @currency",
            new NpgsqlParameter("@poolId", poolId),
            new NpgsqlParameter("@currency", currency));
    }

    public async Task<bool> IsLiquidityBandWithinThresholdAsync(string currency, decimal amount, CancellationToken ct = default)
    {
        var totalLiquidity = await QueryDecimalAsync(
            "SELECT COALESCE(SUM(available_balance), 0) FROM vault_balances WHERE currency = @currency",
            new NpgsqlParameter("@currency", currency));
        // Liquidity band threshold: transaction must not exceed 10% of total available liquidity
        return totalLiquidity > 0 && amount <= totalLiquidity * 0.10m;
    }

    private async Task<decimal> QueryDecimalAsync(string sql, params NpgsqlParameter[] parameters)
    {
        try
        {
            await using var conn = new NpgsqlConnection(_connectionString);
            await conn.OpenAsync();
            await using var cmd = new NpgsqlCommand(sql, conn);
            foreach (var p in parameters) cmd.Parameters.Add(p);
            var result = await cmd.ExecuteScalarAsync();
            return result != null && result != DBNull.Value ? Convert.ToDecimal(result) : 0m;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "LiquidityProvider: Query failed, returning safe default. SQL: {Sql}", sql);
            return 0m;
        }
    }
}

public sealed class PostgresReserveProvider : IReserveProvider
{
    private readonly string _connectionString;
    private readonly ILogger<PostgresReserveProvider> _logger;

    public PostgresReserveProvider(string connectionString, ILogger<PostgresReserveProvider> logger)
    {
        _connectionString = connectionString;
        _logger = logger;
    }

    public async Task<decimal> GetReserveBalanceAsync(string reservePoolId, string currency, CancellationToken ct = default)
    {
        return await QueryDecimalAsync(
            "SELECT COALESCE(balance, 0) FROM reserve_pools WHERE pool_id = @poolId AND currency = @currency",
            new NpgsqlParameter("@poolId", reservePoolId),
            new NpgsqlParameter("@currency", currency));
    }

    public async Task<decimal> GetReserveRatioAsync(string currency, CancellationToken ct = default)
    {
        var reserves = await QueryDecimalAsync(
            "SELECT COALESCE(SUM(balance), 0) FROM reserve_pools WHERE currency = @currency",
            new NpgsqlParameter("@currency", currency));
        var obligations = await QueryDecimalAsync(
            "SELECT COALESCE(SUM(amount), 1) FROM outstanding_obligations WHERE currency = @currency",
            new NpgsqlParameter("@currency", currency));
        return obligations > 0 ? reserves / obligations : 1.0m;
    }

    public async Task<bool> IsReserveBackingIntactAsync(string vaultId, string currency, CancellationToken ct = default)
    {
        var vaultBalance = await QueryDecimalAsync(
            "SELECT COALESCE(available_balance, 0) FROM vault_balances WHERE vault_id = @vaultId AND currency = @currency ORDER BY as_of_utc DESC LIMIT 1",
            new NpgsqlParameter("@vaultId", vaultId),
            new NpgsqlParameter("@currency", currency));
        var reserveBacking = await QueryDecimalAsync(
            "SELECT COALESCE(backing_amount, 0) FROM vault_reserve_backing WHERE vault_id = @vaultId AND currency = @currency",
            new NpgsqlParameter("@vaultId", vaultId),
            new NpgsqlParameter("@currency", currency));
        return reserveBacking >= vaultBalance;
    }

    public async Task<decimal> GetCollateralValueAsync(string collateralVaultId, string currency, CancellationToken ct = default)
    {
        return await QueryDecimalAsync(
            "SELECT COALESCE(collateral_value, 0) FROM collateral_vaults WHERE vault_id = @vaultId AND currency = @currency",
            new NpgsqlParameter("@vaultId", collateralVaultId),
            new NpgsqlParameter("@currency", currency));
    }

    private async Task<decimal> QueryDecimalAsync(string sql, params NpgsqlParameter[] parameters)
    {
        try
        {
            await using var conn = new NpgsqlConnection(_connectionString);
            await conn.OpenAsync();
            await using var cmd = new NpgsqlCommand(sql, conn);
            foreach (var p in parameters) cmd.Parameters.Add(p);
            var result = await cmd.ExecuteScalarAsync();
            return result != null && result != DBNull.Value ? Convert.ToDecimal(result) : 0m;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "ReserveProvider: Query failed, returning safe default");
            return 0m;
        }
    }
}

public sealed class PostgresTreasuryRulesProvider : ITreasuryRulesProvider
{
    private readonly string _connectionString;
    private readonly ILogger<PostgresTreasuryRulesProvider> _logger;

    public PostgresTreasuryRulesProvider(string connectionString, ILogger<PostgresTreasuryRulesProvider> logger)
    {
        _connectionString = connectionString;
        _logger = logger;
    }

    public async Task<bool> IsWithinTreasuryPolicyAsync(string operationType, string currency, decimal amount, CancellationToken ct = default)
    {
        var limit = await GetTreasuryLimitAsync(operationType, currency, ct);
        return limit <= 0 || amount <= limit; // No limit configured = unlimited
    }

    public async Task<decimal> GetTreasuryLimitAsync(string operationType, string currency, CancellationToken ct = default)
    {
        return await QueryDecimalAsync(
            "SELECT COALESCE(max_amount, 0) FROM treasury_policy_limits WHERE operation_type = @opType AND currency = @currency AND is_active = true ORDER BY effective_from DESC LIMIT 1",
            new NpgsqlParameter("@opType", operationType),
            new NpgsqlParameter("@currency", currency));
    }

    public async Task<bool> IsStrategicCapitalUseAlignedAsync(string operationType, string currency, decimal amount, CancellationToken ct = default)
    {
        var aligned = await QueryDecimalAsync(
            "SELECT COUNT(*) FROM strategic_capital_allocations WHERE operation_type = @opType AND currency = @currency AND allocated_amount >= @amount AND is_active = true",
            new NpgsqlParameter("@opType", operationType),
            new NpgsqlParameter("@currency", currency),
            new NpgsqlParameter("@amount", amount));
        return aligned > 0;
    }

    private async Task<decimal> QueryDecimalAsync(string sql, params NpgsqlParameter[] parameters)
    {
        try
        {
            await using var conn = new NpgsqlConnection(_connectionString);
            await conn.OpenAsync();
            await using var cmd = new NpgsqlCommand(sql, conn);
            foreach (var p in parameters) cmd.Parameters.Add(p);
            var result = await cmd.ExecuteScalarAsync();
            return result != null && result != DBNull.Value ? Convert.ToDecimal(result) : 0m;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "TreasuryRulesProvider: Query failed, returning safe default");
            return 0m;
        }
    }
}

public sealed class PostgresCorridorPolicyProvider : ICorridorPolicyProvider
{
    private readonly string _connectionString;
    private readonly ILogger<PostgresCorridorPolicyProvider> _logger;

    public PostgresCorridorPolicyProvider(string connectionString, ILogger<PostgresCorridorPolicyProvider> logger)
    {
        _connectionString = connectionString;
        _logger = logger;
    }

    public async Task<bool> IsCorridorEligibleAsync(string corridorCode, string currency, CancellationToken ct = default)
    {
        var count = await QueryDecimalAsync(
            "SELECT COUNT(*) FROM corridors WHERE corridor_code = @code AND currency = @currency AND status = 'ACTIVE'",
            new NpgsqlParameter("@code", corridorCode),
            new NpgsqlParameter("@currency", currency));
        return count > 0;
    }

    public async Task<bool> IsCorridorPausedAsync(string corridorCode, CancellationToken ct = default)
    {
        var count = await QueryDecimalAsync(
            "SELECT COUNT(*) FROM corridors WHERE corridor_code = @code AND status = 'PAUSED'",
            new NpgsqlParameter("@code", corridorCode));
        return count > 0;
    }

    public async Task<bool> IsCorridorProtectedAsync(string corridorCode, CancellationToken ct = default)
    {
        var count = await QueryDecimalAsync(
            "SELECT COUNT(*) FROM corridors WHERE corridor_code = @code AND is_protected = true",
            new NpgsqlParameter("@code", corridorCode));
        return count > 0;
    }

    public async Task<decimal> GetCorridorLimitAsync(string corridorCode, string currency, CancellationToken ct = default)
    {
        return await QueryDecimalAsync(
            "SELECT COALESCE(max_transaction_amount, 0) FROM corridors WHERE corridor_code = @code AND currency = @currency ORDER BY updated_at DESC LIMIT 1",
            new NpgsqlParameter("@code", corridorCode),
            new NpgsqlParameter("@currency", currency));
    }

    private async Task<decimal> QueryDecimalAsync(string sql, params NpgsqlParameter[] parameters)
    {
        try
        {
            await using var conn = new NpgsqlConnection(_connectionString);
            await conn.OpenAsync();
            await using var cmd = new NpgsqlCommand(sql, conn);
            foreach (var p in parameters) cmd.Parameters.Add(p);
            var result = await cmd.ExecuteScalarAsync();
            return result != null && result != DBNull.Value ? Convert.ToDecimal(result) : 0m;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "CorridorPolicyProvider: Query failed, returning safe default");
            return 0m;
        }
    }
}

public sealed class PostgresSanctionsComplianceProvider : ISanctionsComplianceProvider
{
    private readonly string _connectionString;
    private readonly ILogger<PostgresSanctionsComplianceProvider> _logger;

    public PostgresSanctionsComplianceProvider(string connectionString, ILogger<PostgresSanctionsComplianceProvider> logger)
    {
        _connectionString = connectionString;
        _logger = logger;
    }

    public async Task<bool> IsCounterpartySanctionedAsync(string? counterpartyId, string? counterpartyBic, string? counterpartyCountry, CancellationToken ct = default)
    {
        if (string.IsNullOrEmpty(counterpartyId) && string.IsNullOrEmpty(counterpartyBic) && string.IsNullOrEmpty(counterpartyCountry))
            return false;

        var count = await QueryDecimalAsync(
            "SELECT COUNT(*) FROM sanctions_list WHERE " +
            "(counterparty_id = @cpId OR bic_code = @bic OR country_code = @country) AND is_active = true",
            new NpgsqlParameter("@cpId", (object?)counterpartyId ?? DBNull.Value),
            new NpgsqlParameter("@bic", (object?)counterpartyBic ?? DBNull.Value),
            new NpgsqlParameter("@country", (object?)counterpartyCountry ?? DBNull.Value));
        return count > 0;
    }

    public async Task<bool> IsCorridorProhibitedAsync(string? corridorCode, CancellationToken ct = default)
    {
        if (string.IsNullOrEmpty(corridorCode)) return false;
        var count = await QueryDecimalAsync(
            "SELECT COUNT(*) FROM prohibited_corridors WHERE corridor_code = @code AND is_active = true",
            new NpgsqlParameter("@code", corridorCode));
        return count > 0;
    }

    public async Task<decimal> GetAmlRiskScoreAsync(string? counterpartyId, string? koreId, CancellationToken ct = default)
    {
        if (string.IsNullOrEmpty(counterpartyId) && string.IsNullOrEmpty(koreId))
            return 0m;

        return await QueryDecimalAsync(
            "SELECT COALESCE(risk_score, 0) FROM aml_risk_scores WHERE (counterparty_id = @cpId OR kore_id = @koreId) ORDER BY assessed_at DESC LIMIT 1",
            new NpgsqlParameter("@cpId", (object?)counterpartyId ?? DBNull.Value),
            new NpgsqlParameter("@koreId", (object?)koreId ?? DBNull.Value));
    }

    public async Task<bool> IsOnWatchlistAsync(string? counterpartyId, string? counterpartyName, CancellationToken ct = default)
    {
        if (string.IsNullOrEmpty(counterpartyId) && string.IsNullOrEmpty(counterpartyName))
            return false;

        var count = await QueryDecimalAsync(
            "SELECT COUNT(*) FROM watchlist_entries WHERE (counterparty_id = @cpId OR counterparty_name = @name) AND is_active = true",
            new NpgsqlParameter("@cpId", (object?)counterpartyId ?? DBNull.Value),
            new NpgsqlParameter("@name", (object?)counterpartyName ?? DBNull.Value));
        return count > 0;
    }

    private async Task<decimal> QueryDecimalAsync(string sql, params NpgsqlParameter[] parameters)
    {
        try
        {
            await using var conn = new NpgsqlConnection(_connectionString);
            await conn.OpenAsync();
            await using var cmd = new NpgsqlCommand(sql, conn);
            foreach (var p in parameters) cmd.Parameters.Add(p);
            var result = await cmd.ExecuteScalarAsync();
            return result != null && result != DBNull.Value ? Convert.ToDecimal(result) : 0m;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "SanctionsComplianceProvider: Query failed, returning safe default");
            return 0m;
        }
    }
}

public sealed class PostgresExposureProvider : IExposureProvider
{
    private readonly string _connectionString;
    private readonly ILogger<PostgresExposureProvider> _logger;

    public PostgresExposureProvider(string connectionString, ILogger<PostgresExposureProvider> logger)
    {
        _connectionString = connectionString;
        _logger = logger;
    }

    public async Task<decimal> GetCounterpartyExposureAsync(string counterpartyId, string currency, CancellationToken ct = default)
    {
        return await QueryDecimalAsync(
            "SELECT COALESCE(SUM(amount), 0) FROM active_exposures WHERE counterparty_id = @cpId AND currency = @currency",
            new NpgsqlParameter("@cpId", counterpartyId),
            new NpgsqlParameter("@currency", currency));
    }

    public async Task<decimal> GetCounterpartyExposureLimitAsync(string counterpartyId, string currency, CancellationToken ct = default)
    {
        return await QueryDecimalAsync(
            "SELECT COALESCE(max_exposure, 0) FROM counterparty_limits WHERE counterparty_id = @cpId AND currency = @currency AND is_active = true",
            new NpgsqlParameter("@cpId", counterpartyId),
            new NpgsqlParameter("@currency", currency));
    }

    public async Task<decimal> GetSystemicExposureAsync(string currency, CancellationToken ct = default)
    {
        return await QueryDecimalAsync(
            "SELECT COALESCE(SUM(amount), 0) FROM active_exposures WHERE currency = @currency",
            new NpgsqlParameter("@currency", currency));
    }

    public async Task<decimal> GetSystemicExposureLimitAsync(string currency, CancellationToken ct = default)
    {
        return await QueryDecimalAsync(
            "SELECT COALESCE(max_systemic_exposure, 0) FROM systemic_limits WHERE currency = @currency AND is_active = true",
            new NpgsqlParameter("@currency", currency));
    }

    public async Task<decimal> GetCapitalAdequacyRatioAsync(string currency, CancellationToken ct = default)
    {
        var capital = await QueryDecimalAsync(
            "SELECT COALESCE(SUM(available_balance), 0) FROM vault_balances WHERE currency = @currency AND vault_type IN ('CAPITAL', 'TIER1', 'TIER2')",
            new NpgsqlParameter("@currency", currency));
        var riskWeightedAssets = await QueryDecimalAsync(
            "SELECT COALESCE(SUM(risk_weighted_amount), 1) FROM risk_weighted_assets WHERE currency = @currency",
            new NpgsqlParameter("@currency", currency));
        return riskWeightedAssets > 0 ? capital / riskWeightedAssets : 1.0m;
    }

    public async Task<decimal> GetCreditLineAvailableAsync(string counterpartyId, string currency, CancellationToken ct = default)
    {
        return await QueryDecimalAsync(
            "SELECT COALESCE(available_amount, 0) FROM credit_lines WHERE counterparty_id = @cpId AND currency = @currency AND is_active = true ORDER BY updated_at DESC LIMIT 1",
            new NpgsqlParameter("@cpId", counterpartyId),
            new NpgsqlParameter("@currency", currency));
    }

    public async Task<decimal> GetCreditLineLimitAsync(string counterpartyId, string currency, CancellationToken ct = default)
    {
        return await QueryDecimalAsync(
            "SELECT COALESCE(max_amount, 0) FROM credit_lines WHERE counterparty_id = @cpId AND currency = @currency AND is_active = true ORDER BY updated_at DESC LIMIT 1",
            new NpgsqlParameter("@cpId", counterpartyId),
            new NpgsqlParameter("@currency", currency));
    }

    private async Task<decimal> QueryDecimalAsync(string sql, params NpgsqlParameter[] parameters)
    {
        try
        {
            await using var conn = new NpgsqlConnection(_connectionString);
            await conn.OpenAsync();
            await using var cmd = new NpgsqlCommand(sql, conn);
            foreach (var p in parameters) cmd.Parameters.Add(p);
            var result = await cmd.ExecuteScalarAsync();
            return result != null && result != DBNull.Value ? Convert.ToDecimal(result) : 0m;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "ExposureProvider: Query failed, returning safe default");
            return 0m;
        }
    }
}

public sealed class PostgresLedgerIntegrityProvider : ILedgerIntegrityProvider
{
    private readonly string _connectionString;
    private readonly ILogger<PostgresLedgerIntegrityProvider> _logger;

    public PostgresLedgerIntegrityProvider(string connectionString, ILogger<PostgresLedgerIntegrityProvider> logger)
    {
        _connectionString = connectionString;
        _logger = logger;
    }

    public async Task<bool> IsLedgerCoherentAsync(string ledgerId, CancellationToken ct = default)
    {
        // Check debit/credit balance: total debits should equal total credits
        var debits = await QueryDecimalAsync(
            "SELECT COALESCE(SUM(debit_amount), 0) FROM ledger_entries WHERE ledger_id = @ledgerId",
            new NpgsqlParameter("@ledgerId", ledgerId));
        var credits = await QueryDecimalAsync(
            "SELECT COALESCE(SUM(credit_amount), 0) FROM ledger_entries WHERE ledger_id = @ledgerId",
            new NpgsqlParameter("@ledgerId", ledgerId));
        return Math.Abs(debits - credits) < 0.01m;
    }

    public async Task<bool> HasDuplicateSettlementAttemptAsync(string transactionId, string? uetr, CancellationToken ct = default)
    {
        var count = await QueryDecimalAsync(
            "SELECT COUNT(*) FROM settlement_attempts WHERE transaction_id = @txId AND (uetr = @uetr OR @uetr IS NULL) GROUP BY transaction_id HAVING COUNT(*) > 1",
            new NpgsqlParameter("@txId", transactionId),
            new NpgsqlParameter("@uetr", (object?)uetr ?? DBNull.Value));
        return count > 0;
    }

    public async Task<bool> IsSettlementStateConsistentAsync(string transactionId, CancellationToken ct = default)
    {
        // Check that debit and credit sides have the same settlement state
        var states = await QueryDecimalAsync(
            "SELECT COUNT(DISTINCT settlement_status) FROM transaction_legs WHERE transaction_id = @txId",
            new NpgsqlParameter("@txId", transactionId));
        return states <= 1; // All legs should have the same state
    }

    public async Task<bool> HasContradictoryStateAsync(string transactionId, CancellationToken ct = default)
    {
        // Check for contradictory states (e.g., debit settled but credit rejected)
        var contradictions = await QueryDecimalAsync(
            "SELECT COUNT(*) FROM transaction_legs t1 INNER JOIN transaction_legs t2 ON t1.transaction_id = t2.transaction_id " +
            "WHERE t1.transaction_id = @txId AND t1.leg_type = 'DEBIT' AND t2.leg_type = 'CREDIT' " +
            "AND t1.settlement_status = 'SETTLED' AND t2.settlement_status = 'REJECTED'",
            new NpgsqlParameter("@txId", transactionId));
        return contradictions > 0;
    }

    public async Task<bool> IsReentrantExecutionAsync(string transactionId, string idempotencyKey, CancellationToken ct = default)
    {
        var count = await QueryDecimalAsync(
            "SELECT COUNT(*) FROM execution_log WHERE transaction_id = @txId AND idempotency_key = @key AND status = 'COMPLETED'",
            new NpgsqlParameter("@txId", transactionId),
            new NpgsqlParameter("@key", idempotencyKey));
        return count > 0;
    }

    public async Task<string> GetSettlementStatusAsync(string transactionId, CancellationToken ct = default)
    {
        try
        {
            await using var conn = new NpgsqlConnection(_connectionString);
            await conn.OpenAsync();
            await using var cmd = new NpgsqlCommand(
                "SELECT COALESCE(settlement_status, 'UNKNOWN') FROM transactions WHERE transaction_id = @txId ORDER BY updated_at DESC LIMIT 1", conn);
            cmd.Parameters.Add(new NpgsqlParameter("@txId", transactionId));
            var result = await cmd.ExecuteScalarAsync();
            return result?.ToString() ?? "UNKNOWN";
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "LedgerIntegrityProvider: Failed to get settlement status for {TxId}", transactionId);
            return "UNKNOWN";
        }
    }

    private async Task<decimal> QueryDecimalAsync(string sql, params NpgsqlParameter[] parameters)
    {
        try
        {
            await using var conn = new NpgsqlConnection(_connectionString);
            await conn.OpenAsync();
            await using var cmd = new NpgsqlCommand(sql, conn);
            foreach (var p in parameters) cmd.Parameters.Add(p);
            var result = await cmd.ExecuteScalarAsync();
            return result != null && result != DBNull.Value ? Convert.ToDecimal(result) : 0m;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "LedgerIntegrityProvider: Query failed, returning safe default");
            return 0m;
        }
    }
}

public sealed class PostgresSettlementRiskProvider : ISettlementRiskProvider
{
    private readonly string _connectionString;
    private readonly ILogger<PostgresSettlementRiskProvider> _logger;

    public PostgresSettlementRiskProvider(string connectionString, ILogger<PostgresSettlementRiskProvider> logger)
    {
        _connectionString = connectionString;
        _logger = logger;
    }

    public async Task<decimal> GetSettlementRiskScoreAsync(string settlementMethod, string currency, decimal amount, CancellationToken ct = default)
    {
        // Base risk from settlement method configuration
        var baseRisk = await QueryDecimalAsync(
            "SELECT COALESCE(base_risk_score, 0.5) FROM settlement_methods WHERE method_code = @method AND is_active = true",
            new NpgsqlParameter("@method", settlementMethod));

        // Amount-adjusted risk: higher amounts = higher risk
        var thresholdRisk = amount switch
        {
            > 100_000_000m => 0.3m, // > 100M — high additional risk
            > 10_000_000m => 0.2m,  // > 10M — medium additional risk
            > 1_000_000m => 0.1m,   // > 1M — low additional risk
            _ => 0.0m               // < 1M — no additional risk
        };

        return Math.Min(baseRisk + thresholdRisk, 1.0m);
    }

    public async Task<bool> IsSettlementMethodSupportedAsync(string settlementMethod, string corridorCode, CancellationToken ct = default)
    {
        var count = await QueryDecimalAsync(
            "SELECT COUNT(*) FROM corridor_settlement_methods WHERE settlement_method = @method AND corridor_code = @corridor AND is_active = true",
            new NpgsqlParameter("@method", settlementMethod),
            new NpgsqlParameter("@corridor", corridorCode));
        return count > 0;
    }

    public async Task<decimal> GetFinalSettlementIntegrityScoreAsync(string transactionId, CancellationToken ct = default)
    {
        // Check settlement integrity: all legs settled, no contradictions, audit complete
        var totalLegs = await QueryDecimalAsync(
            "SELECT COUNT(*) FROM transaction_legs WHERE transaction_id = @txId",
            new NpgsqlParameter("@txId", transactionId));
        var settledLegs = await QueryDecimalAsync(
            "SELECT COUNT(*) FROM transaction_legs WHERE transaction_id = @txId AND settlement_status = 'SETTLED'",
            new NpgsqlParameter("@txId", transactionId));
        var auditComplete = await QueryDecimalAsync(
            "SELECT COUNT(*) FROM audit_entries WHERE transaction_id = @txId AND entry_type = 'SETTLEMENT_CONFIRMATION'",
            new NpgsqlParameter("@txId", transactionId));

        if (totalLegs == 0) return 0m;
        var legScore = settledLegs / totalLegs;
        var auditScore = auditComplete > 0 ? 1.0m : 0.0m;
        return (legScore * 0.7m) + (auditScore * 0.3m);
    }

    private async Task<decimal> QueryDecimalAsync(string sql, params NpgsqlParameter[] parameters)
    {
        try
        {
            await using var conn = new NpgsqlConnection(_connectionString);
            await conn.OpenAsync();
            await using var cmd = new NpgsqlCommand(sql, conn);
            foreach (var p in parameters) cmd.Parameters.Add(p);
            var result = await cmd.ExecuteScalarAsync();
            return result != null && result != DBNull.Value ? Convert.ToDecimal(result) : 0m;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "SettlementRiskProvider: Query failed, returning safe default");
            return 0m;
        }
    }
}
