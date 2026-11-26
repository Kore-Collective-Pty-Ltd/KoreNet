<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
using System.Data.Common;
using System.Globalization;
using KoreNet.Common.Persistence;
using Microsoft.Extensions.Logging;
using Microsoft.Data.SqlClient;

namespace KoreNet.Governance.Providers;

internal static class SqlServerGovernanceCompatibility
========
using Microsoft.Extensions.Logging;

using System.Globalization;
using System.Data.Common;
using KoreNet.Common.Persistence;

namespace KoreNet.Governance.Providers;

internal static class SqlGovernanceCompatibility
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
{
    public static async Task<bool> RelationExistsAsync(
        string connectionString,
        ILogger logger,
        string relation,
        CancellationToken ct = default)
    {
        var cacheKey = SchemaCacheKey(connectionString, "rel", null, relation);
        if (KoreDb.TryGetCachedSchemaCheck(cacheKey, out var cached))
        {
            return cached;
        }

        try
        {
            await using var conn = KoreDb.CreateResolved(connectionString);
            await conn.OpenAsync(ct);
            var exists = await RelationExistsAsync(conn, relation, ct);
            KoreDb.CacheSchemaCheck(cacheKey, exists);
            return exists;
        }
        catch (Exception ex)
        {
            logger.LogDebug(ex, "Governance compatibility: relation existence check failed for {Relation}", relation);
            return false;
        }
    }

    /// <summary>
    /// Schema-check cache key for callers that hold only a connection string, so a cached
    /// answer skips opening a connection. Failed checks are never cached.
    /// </summary>
    internal static string SchemaCacheKey(string connectionString, string kind, string? schema, string table, string? column = null)
        => $"gov:{StringComparer.Ordinal.GetHashCode(connectionString):x8}|{kind}|{schema ?? "*"}|{table}|{column}";

    public static async Task<decimal> QueryVaultBalanceAsync(
        string connectionString,
        ILogger logger,
        string vaultId,
        string currency,
        CancellationToken ct = default)
    {
        try
        {
            await using var conn = KoreDb.CreateResolved(connectionString);
            await conn.OpenAsync(ct);

            if (!await RelationExistsAsync(conn, "vault_balances", ct))
            {
                logger.LogDebug("Governance compatibility: vault_balances relation not found");
                return 0m;
            }

            var balanceExpression = await ResolveVaultBalanceExpressionAsync(conn, logger, ct);
            var orderColumn = await ResolveVaultBalanceOrderColumnAsync(conn, ct);
            var sql = $"SELECT {balanceExpression} FROM vault_balances WHERE vault_id = @vaultId AND currency = @currency ORDER BY {orderColumn} DESC LIMIT 1";

<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            await using var cmd = conn.Command(KoreDb.Sql(sql, sourceDb: "korenet_fabric"));
========
            await using var cmd = conn.Command(KoreDb.Sql(sql, null, "korenet_fabric"));
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
            cmd.AddParam("@vaultId", vaultId);
            cmd.AddParam("@currency", currency);
            var result = await cmd.ExecuteScalarAsync(ct);
            return result != null && result != DBNull.Value ? Convert.ToDecimal(result) : 0m;
        }
        catch (Exception ex)
        {
            logger.LogWarning(ex, "Governance compatibility: vault balance query failed for vault {VaultId} {Currency}", vaultId, currency);
            return 0m;
        }
    }

    public static async Task<decimal> QueryVaultBalanceSumAsync(
        string connectionString,
        ILogger logger,
        string currency,
        IReadOnlyCollection<string>? vaultTypes = null,
        CancellationToken ct = default)
    {
        try
        {
            await using var conn = KoreDb.CreateResolved(connectionString);
            await conn.OpenAsync(ct);

            if (!await RelationExistsAsync(conn, "vault_balances", ct))
            {
                logger.LogDebug("Governance compatibility: vault_balances relation not found");
                return 0m;
            }

            var balanceExpression = await ResolveVaultBalanceExpressionAsync(conn, logger, ct);
            var sql = $"SELECT COALESCE(SUM({balanceExpression}), 0) FROM vault_balances WHERE currency = @currency";

            var isSqlServer = KoreDb.IsSqlServer(KoreDb.Provider());
            var hasVaultType = vaultTypes is { Count: > 0 } && await ColumnExistsAsync(conn, "vault_balances", "vault_type", ct);
            if (hasVaultType && isSqlServer)
            {
                sql += $" AND vault_type IN ({string.Join(", ", vaultTypes!.Select((_, i) => $"@vaultType{i}"))})";
            }
            else if (hasVaultType)
            {
                sql += " AND vault_type IN (SELECT [value] FROM STRING_SPLIT(@vaultTypes, ','))";
            }
            else if (vaultTypes is { Count: > 0 })
            {
                logger.LogDebug("Governance compatibility: vault_balances.vault_type not found; skipping vault type filter");
            }

<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            await using var cmd = conn.Command(KoreDb.Sql(sql, sourceDb: "korenet_fabric"));
            cmd.AddParam("@currency", currency);
            if (hasVaultType)
            {
                cmd.AddParam("@vaultTypes", string.Join(',', vaultTypes!));
========
            await using var cmd = conn.Command(KoreDb.Sql(sql, null, "korenet_fabric"));
            cmd.AddParam("@currency", currency);
            if (hasVaultType && isSqlServer)
            {
                var i = 0;
                foreach (var vt in vaultTypes!) cmd.AddParam($"@vaultType{i++}", vt);
            }
            else if (hasVaultType)
            {
                cmd.AddParam("@vaultTypes", vaultTypes!.ToArray());
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
            }

            var result = await cmd.ExecuteScalarAsync(ct);
            return result != null && result != DBNull.Value ? Convert.ToDecimal(result) : 0m;
        }
        catch (Exception ex)
        {
            logger.LogWarning(ex, "Governance compatibility: vault balance aggregate query failed for {Currency}", currency);
            return 0m;
        }
    }

    private static async Task<string> ResolveVaultBalanceExpressionAsync(
        DbConnection conn,
        ILogger logger,
        CancellationToken ct)
    {
        var hasAvailableBalance = await ColumnExistsAsync(conn, "vault_balances", "available_balance", ct);
        var hasAvailableBalanceCents = await ColumnExistsAsync(conn, "vault_balances", "available_balance_cents", ct);
        var hasBalance = await ColumnExistsAsync(conn, "vault_balances", "balance", ct);
        var hasBalanceCents = await ColumnExistsAsync(conn, "vault_balances", "balance_cents", ct);
        var hasPendingDebits = await ColumnExistsAsync(conn, "vault_balances", "pending_debits", ct);
        var hasPendingDebitsCents = await ColumnExistsAsync(conn, "vault_balances", "pending_debits_cents", ct);

        if (hasAvailableBalance && hasBalance && hasPendingDebits)
        {
            return "COALESCE(available_balance, balance - pending_debits, balance, 0)";
        }

        if (hasAvailableBalance)
        {
            return "COALESCE(available_balance, 0)";
        }

        if (hasBalance && hasPendingDebits)
        {
            return "COALESCE(balance - pending_debits, balance, 0)";
        }

        if (hasBalance)
        {
            return "COALESCE(balance, 0)";
        }

        if (hasAvailableBalanceCents && hasBalanceCents && hasPendingDebitsCents)
        {
            return "COALESCE(available_balance_cents, balance_cents - pending_debits_cents, balance_cents, 0) / 100.0";
        }

        if (hasAvailableBalanceCents)
        {
            return "COALESCE(available_balance_cents, 0) / 100.0";
        }

        if (hasBalanceCents && hasPendingDebitsCents)
        {
            return "COALESCE(balance_cents - pending_debits_cents, balance_cents, 0) / 100.0";
        }

        if (hasBalanceCents)
        {
            return "COALESCE(balance_cents, 0) / 100.0";
        }

        logger.LogDebug("Governance compatibility: no compatible balance columns found on vault_balances");
        return "0";
    }

    private static async Task<string> ResolveVaultBalanceOrderColumnAsync(DbConnection conn, CancellationToken ct)
    {
        if (await ColumnExistsAsync(conn, "vault_balances", "updated_at", ct))
        {
            return "updated_at";
        }

        if (await ColumnExistsAsync(conn, "vault_balances", "last_updated", ct))
        {
            return "last_updated";
        }

        if (await ColumnExistsAsync(conn, "vault_balances", "created_at", ct))
        {
            return "created_at";
        }

        return "vault_id";
    }

<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
    private static async Task<bool> RelationExistsAsync(DbConnection conn, string relation, CancellationToken ct)
    {
        await using var cmd = conn.Command(KoreDb.Sql("SELECT CASE WHEN OBJECT_ID(@qualifiedRelation) IS NOT NULL OR OBJECT_ID(@relation) IS NOT NULL THEN CAST(1 AS bit) ELSE CAST(0 AS bit) END", sourceDb: "korenet_fabric"));
        cmd.AddParam("@relation", relation);
        cmd.AddParam("@qualifiedRelation", $"fabric.{relation}");
        var result = await cmd.ExecuteScalarAsync(ct);
        return result is bool exists && exists;
    }

    private static async Task<bool> ColumnExistsAsync(DbConnection conn, string table, string column, CancellationToken ct)
    {
        await using var cmd = conn.Command(KoreDb.Sql(
            "SELECT CASE WHEN EXISTS (" +
            "SELECT 1 FROM information_schema.columns " +
            "WHERE table_name = @table AND column_name = @column " +
            "AND table_schema NOT IN ('pg_catalog', 'information_schema')) " +
            "THEN CAST(1 AS bit) ELSE CAST(0 AS bit) END", sourceDb: "korenet_fabric"));
        cmd.AddParam("@table", table);
        cmd.AddParam("@column", column);
        var result = await cmd.ExecuteScalarAsync(ct);
        return result is bool exists && exists;
========
    private static Task<bool> RelationExistsAsync(DbConnection conn, string relation, CancellationToken ct)
        => KoreDb.RelationExistsAsync(conn, null, relation, ct);

    private static Task<bool> ColumnExistsAsync(DbConnection conn, string table, string column, CancellationToken ct)
        => KoreDb.ColumnExistsAsync(conn, null, table, column, ct);

    /// <summary>
    /// Extracts FROM/JOIN/INTO/UPDATE table refs from a SQL statement and returns
    /// true when any of them is missing from the active database. Under SqlServer the
    /// korenet_fabric schema map applies (public -> fabric, unqualified -> fabric);
    /// unqualified names are checked across all schemas. Lets callers
    /// fail closed quietly on tables that were never created/migrated.
    /// </summary>
    public static async Task<bool> MissingRelationAsync(
        DbConnection conn, string sql, ILogger logger, CancellationToken ct = default)
    {
        var isSqlServer = KoreDb.IsSqlServer(KoreDb.Provider());
        foreach (System.Text.RegularExpressions.Match m in
                 System.Text.RegularExpressions.Regex.Matches(
                     sql, @"(?:FROM|JOIN|INTO|UPDATE)\s+(?:(\w+)\.)?(\w+)",
                     System.Text.RegularExpressions.RegexOptions.IgnoreCase))
        {
            var schema = m.Groups[1].Success ? m.Groups[1].Value : null;
            var table = m.Groups[2].Value;
            if (string.Equals(schema, "information_schema", StringComparison.OrdinalIgnoreCase)
                || string.Equals(schema, "sys", StringComparison.OrdinalIgnoreCase)
                || string.Equals(schema, "pg_catalog", StringComparison.OrdinalIgnoreCase))
            {
                continue;
            }

            string? checkSchema = !isSqlServer ? schema
                : schema is null || string.Equals(schema, "public", StringComparison.OrdinalIgnoreCase)
                    ? "fabric" : schema;
            if (string.Equals(checkSchema, "pg_catalog", StringComparison.OrdinalIgnoreCase)
                || string.Equals(checkSchema, "information_schema", StringComparison.OrdinalIgnoreCase))
            {
                continue;
            }

            if (!await KoreDb.RelationExistsAsync(conn, checkSchema, table, ct))
            {
                logger.LogDebug(
                    "Governance compatibility: {Schema}.{Table} not found; returning safe default",
                    checkSchema ?? "*", table);
                return true;
            }
        }

        return false;
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
    }
}

/// <summary>
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
/// SQL Server-backed implementation of all governance data provider interfaces.
/// Queries real ledger, vault, treasury, corridor, compliance, exposure, and settlement data
/// from the KoreNet Azure SQL database. No stubs — all queries hit real tables.
/// Version 7.7.7 — Full production governance data providers.
/// </summary>
public sealed class SqlServerLiquidityProvider : ILiquidityProvider
{
    private readonly string _connectionString;
    private readonly ILogger<SqlServerLiquidityProvider> _logger;

    public SqlServerLiquidityProvider(string connectionString, ILogger<SqlServerLiquidityProvider> logger)
========
/// Azure SQL-backed implementation of all governance data provider interfaces.
/// Queries real ledger, vault, treasury, corridor, compliance, exposure, and settlement data
/// from the KoreNetProd Azure SQL database. No stubs — all queries hit real tables.
/// Version 7.7.7 — Full production governance data providers.
/// </summary>
public sealed class SqlLiquidityProvider : ILiquidityProvider
{
    private readonly string _connectionString;
    private readonly ILogger<SqlLiquidityProvider> _logger;

    public SqlLiquidityProvider(string connectionString, ILogger<SqlLiquidityProvider> logger)
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
    {
        _connectionString = connectionString;
        _logger = logger;
    }

    public async Task<decimal> GetAvailableLiquidityAsync(string vaultId, string currency, CancellationToken ct = default)
    {
        _logger.LogDebug("LiquidityProvider: Querying available liquidity for vault {VaultId} {Currency}", vaultId, currency);
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
        return await SqlServerGovernanceCompatibility.QueryVaultBalanceAsync(_connectionString, _logger, vaultId, currency, ct);
========
        return await SqlGovernanceCompatibility.QueryVaultBalanceAsync(_connectionString, _logger, vaultId, currency, ct);
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
    }

    public async Task<decimal> GetLiquidityCoverageRatioAsync(string currency, CancellationToken ct = default)
    {
        _logger.LogDebug("LiquidityProvider: Querying LCR for {Currency}", currency);
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
        var hqla = await SqlServerGovernanceCompatibility.QueryVaultBalanceSumAsync(_connectionString, _logger, currency, new[] { "HQLA" }, ct);
        var netOutflows = await QueryDecimalAsync(
            "SELECT COALESCE(SUM(amount), 1) FROM projected_outflows WHERE currency = @currency AND horizon_days <= 30",
            new SqlParameter("@currency", currency));
========
        var hqla = await SqlGovernanceCompatibility.QueryVaultBalanceSumAsync(_connectionString, _logger, currency, new[] { "HQLA" }, ct);
        var netOutflows = await QueryDecimalAsync(
            "SELECT COALESCE(SUM(amount), 1) FROM projected_outflows WHERE currency = @currency AND horizon_days <= 30",
            ("@currency", currency));
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
        return netOutflows > 0 ? hqla / netOutflows : 1.0m;
    }

    public async Task<decimal> GetLiquidityPoolBalanceAsync(string poolId, string currency, CancellationToken ct = default)
    {
        _logger.LogDebug("LiquidityProvider: Querying pool balance for {PoolId} {Currency}", poolId, currency);
        return await QueryDecimalAsync(
            "SELECT COALESCE(balance, 0) FROM liquidity_pools WHERE pool_id = @poolId AND currency = @currency",
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            new SqlParameter("@poolId", poolId),
            new SqlParameter("@currency", currency));
========
            ("@poolId", poolId),
            ("@currency", currency));
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
    }

    public async Task<bool> IsLiquidityBandWithinThresholdAsync(string currency, decimal amount, CancellationToken ct = default)
    {
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
        var totalLiquidity = await SqlServerGovernanceCompatibility.QueryVaultBalanceSumAsync(_connectionString, _logger, currency, ct: ct);
========
        var totalLiquidity = await SqlGovernanceCompatibility.QueryVaultBalanceSumAsync(_connectionString, _logger, currency, ct: ct);
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
        // Liquidity band threshold: transaction must not exceed 10% of total available liquidity
        return totalLiquidity > 0 && amount <= totalLiquidity * 0.10m;
    }

<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
    private async Task<decimal> QueryDecimalAsync(string sql, params SqlParameter[] parameters)
========
    private async Task<decimal> QueryDecimalAsync(string sql, params (string Name, object? Value)[] parameters)
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
    {
        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync();
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            await using var cmd = conn.Command(KoreDb.Sql(sql, sourceDb: "korenet_fabric"));
            foreach (var p in parameters) cmd.Parameters.Add(p);
========
            if (await SqlGovernanceCompatibility.MissingRelationAsync(conn, sql, _logger))
            {
                return 0m;
            }
            await using var cmd = conn.Command(KoreDb.Sql(sql, null, "korenet_fabric"));
            foreach (var (name, value) in parameters) cmd.AddParam(name, value);
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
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

<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
public sealed class SqlServerReserveProvider : IReserveProvider
{
    private readonly string _connectionString;
    private readonly ILogger<SqlServerReserveProvider> _logger;

    public SqlServerReserveProvider(string connectionString, ILogger<SqlServerReserveProvider> logger)
========
public sealed class SqlReserveProvider : IReserveProvider
{
    private readonly string _connectionString;
    private readonly ILogger<SqlReserveProvider> _logger;

    public SqlReserveProvider(string connectionString, ILogger<SqlReserveProvider> logger)
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
    {
        _connectionString = connectionString;
        _logger = logger;
    }

    public async Task<decimal> GetReserveBalanceAsync(string reservePoolId, string currency, CancellationToken ct = default)
    {
        return await QueryDecimalAsync(
            "SELECT COALESCE(balance, 0) FROM reserve_pools WHERE pool_id = @poolId AND currency = @currency",
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            new SqlParameter("@poolId", reservePoolId),
            new SqlParameter("@currency", currency));
========
            ("@poolId", reservePoolId),
            ("@currency", currency));
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
    }

    public async Task<decimal> GetReserveRatioAsync(string currency, CancellationToken ct = default)
    {
        var reserves = await QueryDecimalAsync(
            "SELECT COALESCE(SUM(balance), 0) FROM reserve_pools WHERE currency = @currency",
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            new SqlParameter("@currency", currency));
        var obligations = await QueryDecimalAsync(
            "SELECT COALESCE(SUM(amount), 1) FROM outstanding_obligations WHERE currency = @currency",
            new SqlParameter("@currency", currency));
========
            ("@currency", currency));
        var obligations = await QueryDecimalAsync(
            "SELECT COALESCE(SUM(amount), 1) FROM outstanding_obligations WHERE currency = @currency",
            ("@currency", currency));
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
        return obligations > 0 ? reserves / obligations : 1.0m;
    }

    public async Task<bool> IsReserveBackingIntactAsync(string vaultId, string currency, CancellationToken ct = default)
    {
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
        var vaultBalance = await SqlServerGovernanceCompatibility.QueryVaultBalanceAsync(_connectionString, _logger, vaultId, currency, ct);
        var reserveBacking = await QueryDecimalAsync(
            "SELECT COALESCE(backing_amount, 0) FROM vault_reserve_backing WHERE vault_id = @vaultId AND currency = @currency",
            new SqlParameter("@vaultId", vaultId),
            new SqlParameter("@currency", currency));
========
        var vaultBalance = await SqlGovernanceCompatibility.QueryVaultBalanceAsync(_connectionString, _logger, vaultId, currency, ct);
        var reserveBacking = await QueryDecimalAsync(
            "SELECT COALESCE(backing_amount, 0) FROM vault_reserve_backing WHERE vault_id = @vaultId AND currency = @currency",
            ("@vaultId", vaultId),
            ("@currency", currency));
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
        return reserveBacking >= vaultBalance;
    }

    public async Task<decimal> GetCollateralValueAsync(string collateralVaultId, string currency, CancellationToken ct = default)
    {
        return await QueryDecimalAsync(
            "SELECT COALESCE(collateral_value, 0) FROM collateral_vaults WHERE vault_id = @vaultId AND currency = @currency",
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            new SqlParameter("@vaultId", collateralVaultId),
            new SqlParameter("@currency", currency));
    }

    private async Task<decimal> QueryDecimalAsync(string sql, params SqlParameter[] parameters)
========
            ("@vaultId", collateralVaultId),
            ("@currency", currency));
    }

    private async Task<decimal> QueryDecimalAsync(string sql, params (string Name, object? Value)[] parameters)
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
    {
        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync();
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            await using var cmd = conn.Command(KoreDb.Sql(sql, sourceDb: "korenet_fabric"));
            foreach (var p in parameters) cmd.Parameters.Add(p);
========
            if (await SqlGovernanceCompatibility.MissingRelationAsync(conn, sql, _logger))
            {
                return 0m;
            }
            await using var cmd = conn.Command(KoreDb.Sql(sql, null, "korenet_fabric"));
            foreach (var (name, value) in parameters) cmd.AddParam(name, value);
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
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

<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
public sealed class SqlServerTreasuryRulesProvider : ITreasuryRulesProvider
{
    private readonly string _connectionString;
    private readonly ILogger<SqlServerTreasuryRulesProvider> _logger;

    public SqlServerTreasuryRulesProvider(string connectionString, ILogger<SqlServerTreasuryRulesProvider> logger)
========
public sealed class SqlTreasuryRulesProvider : ITreasuryRulesProvider
{
    private readonly string _connectionString;
    private readonly ILogger<SqlTreasuryRulesProvider> _logger;

    public SqlTreasuryRulesProvider(string connectionString, ILogger<SqlTreasuryRulesProvider> logger)
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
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
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            new SqlParameter("@opType", operationType),
            new SqlParameter("@currency", currency));
========
            ("@opType", operationType),
            ("@currency", currency));
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
    }

    public async Task<bool> IsStrategicCapitalUseAlignedAsync(string operationType, string currency, decimal amount, CancellationToken ct = default)
    {
        var aligned = await QueryDecimalAsync(
            "SELECT COUNT(*) FROM strategic_capital_allocations WHERE operation_type = @opType AND currency = @currency AND allocated_amount >= @amount AND is_active = true",
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            new SqlParameter("@opType", operationType),
            new SqlParameter("@currency", currency),
            new SqlParameter("@amount", amount));
        return aligned > 0;
    }

    private async Task<decimal> QueryDecimalAsync(string sql, params SqlParameter[] parameters)
========
            ("@opType", operationType),
            ("@currency", currency),
            ("@amount", amount));
        return aligned > 0;
    }

    private async Task<decimal> QueryDecimalAsync(string sql, params (string Name, object? Value)[] parameters)
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
    {
        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync();
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            await using var cmd = conn.Command(KoreDb.Sql(sql, sourceDb: "korenet_fabric"));
            foreach (var p in parameters) cmd.Parameters.Add(p);
========
            if (await SqlGovernanceCompatibility.MissingRelationAsync(conn, sql, _logger))
            {
                return 0m;
            }
            await using var cmd = conn.Command(KoreDb.Sql(sql, null, "korenet_fabric"));
            foreach (var (name, value) in parameters) cmd.AddParam(name, value);
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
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

<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
public sealed class SqlServerCorridorPolicyProvider : ICorridorPolicyProvider
{
    private readonly string _connectionString;
    private readonly ILogger<SqlServerCorridorPolicyProvider> _logger;

    public SqlServerCorridorPolicyProvider(string connectionString, ILogger<SqlServerCorridorPolicyProvider> logger)
========
public sealed class SqlCorridorPolicyProvider : ICorridorPolicyProvider
{
    private readonly string _connectionString;
    private readonly ILogger<SqlCorridorPolicyProvider> _logger;

    public SqlCorridorPolicyProvider(string connectionString, ILogger<SqlCorridorPolicyProvider> logger)
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
    {
        _connectionString = connectionString;
        _logger = logger;
    }

    public async Task<bool> IsCorridorEligibleAsync(string corridorCode, string currency, CancellationToken ct = default)
    {
        var count = await QueryDecimalAsync(
            "SELECT COUNT(*) FROM corridors WHERE corridor_code = @code AND currency = @currency AND status = 'ACTIVE'",
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            new SqlParameter("@code", corridorCode),
            new SqlParameter("@currency", currency));
========
            ("@code", corridorCode),
            ("@currency", currency));
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
        return count > 0;
    }

    public async Task<bool> IsCorridorPausedAsync(string corridorCode, CancellationToken ct = default)
    {
        var count = await QueryDecimalAsync(
            "SELECT COUNT(*) FROM corridors WHERE corridor_code = @code AND status = 'PAUSED'",
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            new SqlParameter("@code", corridorCode));
========
            ("@code", corridorCode));
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
        return count > 0;
    }

    public async Task<bool> IsCorridorProtectedAsync(string corridorCode, CancellationToken ct = default)
    {
        var count = await QueryDecimalAsync(
            "SELECT COUNT(*) FROM corridors WHERE corridor_code = @code AND is_protected = true",
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            new SqlParameter("@code", corridorCode));
========
            ("@code", corridorCode));
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
        return count > 0;
    }

    public async Task<decimal> GetCorridorLimitAsync(string corridorCode, string currency, CancellationToken ct = default)
    {
        return await QueryDecimalAsync(
            "SELECT COALESCE(max_transaction_amount, 0) FROM corridors WHERE corridor_code = @code AND currency = @currency ORDER BY updated_at DESC LIMIT 1",
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            new SqlParameter("@code", corridorCode),
            new SqlParameter("@currency", currency));
    }

    private async Task<decimal> QueryDecimalAsync(string sql, params SqlParameter[] parameters)
========
            ("@code", corridorCode),
            ("@currency", currency));
    }

    private async Task<decimal> QueryDecimalAsync(string sql, params (string Name, object? Value)[] parameters)
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
    {
        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync();
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            await using var cmd = conn.Command(KoreDb.Sql(sql, sourceDb: "korenet_fabric"));
            foreach (var p in parameters) cmd.Parameters.Add(p);
========
            if (await SqlGovernanceCompatibility.MissingRelationAsync(conn, sql, _logger))
            {
                return 0m;
            }
            await using var cmd = conn.Command(KoreDb.Sql(sql, null, "korenet_fabric"));
            foreach (var (name, value) in parameters) cmd.AddParam(name, value);
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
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

<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
public sealed class SqlServerSanctionsComplianceProvider : ISanctionsComplianceProvider
{
    private readonly string _connectionString;
    private readonly ILogger<SqlServerSanctionsComplianceProvider> _logger;

    public SqlServerSanctionsComplianceProvider(string connectionString, ILogger<SqlServerSanctionsComplianceProvider> logger)
========
public sealed class SqlSanctionsComplianceProvider : ISanctionsComplianceProvider
{
    private readonly string _connectionString;
    private readonly ILogger<SqlSanctionsComplianceProvider> _logger;

    public SqlSanctionsComplianceProvider(string connectionString, ILogger<SqlSanctionsComplianceProvider> logger)
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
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
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            new SqlParameter("@cpId", (object?)counterpartyId ?? DBNull.Value),
            new SqlParameter("@bic", (object?)counterpartyBic ?? DBNull.Value),
            new SqlParameter("@country", (object?)counterpartyCountry ?? DBNull.Value));
========
            ("@cpId", (object?)counterpartyId ?? DBNull.Value),
            ("@bic", (object?)counterpartyBic ?? DBNull.Value),
            ("@country", (object?)counterpartyCountry ?? DBNull.Value));
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
        return count > 0;
    }

    public async Task<bool> IsCorridorProhibitedAsync(string? corridorCode, CancellationToken ct = default)
    {
        if (string.IsNullOrEmpty(corridorCode)) return false;
        var count = await QueryDecimalAsync(
            "SELECT COUNT(*) FROM prohibited_corridors WHERE corridor_code = @code AND is_active = true",
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            new SqlParameter("@code", corridorCode));
========
            ("@code", corridorCode));
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
        return count > 0;
    }

    public async Task<decimal> GetAmlRiskScoreAsync(string? counterpartyId, string? koreId, CancellationToken ct = default)
    {
        if (string.IsNullOrEmpty(counterpartyId) && string.IsNullOrEmpty(koreId))
            return 0m;

        return await QueryDecimalAsync(
            "SELECT COALESCE(risk_score, 0) FROM aml_risk_scores WHERE (counterparty_id = @cpId OR kore_id = @koreId) ORDER BY assessed_at DESC LIMIT 1",
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            new SqlParameter("@cpId", (object?)counterpartyId ?? DBNull.Value),
            new SqlParameter("@koreId", (object?)koreId ?? DBNull.Value));
========
            ("@cpId", (object?)counterpartyId ?? DBNull.Value),
            ("@koreId", (object?)koreId ?? DBNull.Value));
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
    }

    public async Task<bool> IsOnWatchlistAsync(string? counterpartyId, string? counterpartyName, CancellationToken ct = default)
    {
        if (string.IsNullOrEmpty(counterpartyId) && string.IsNullOrEmpty(counterpartyName))
            return false;

        var count = await QueryDecimalAsync(
            "SELECT COUNT(*) FROM watchlist_entries WHERE (counterparty_id = @cpId OR counterparty_name = @name) AND is_active = true",
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            new SqlParameter("@cpId", (object?)counterpartyId ?? DBNull.Value),
            new SqlParameter("@name", (object?)counterpartyName ?? DBNull.Value));
        return count > 0;
    }

    private async Task<decimal> QueryDecimalAsync(string sql, params SqlParameter[] parameters)
========
            ("@cpId", (object?)counterpartyId ?? DBNull.Value),
            ("@name", (object?)counterpartyName ?? DBNull.Value));
        return count > 0;
    }

    private async Task<decimal> QueryDecimalAsync(string sql, params (string Name, object? Value)[] parameters)
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
    {
        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync();
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            await using var cmd = conn.Command(KoreDb.Sql(sql, sourceDb: "korenet_fabric"));
            foreach (var p in parameters) cmd.Parameters.Add(p);
========
            if (await SqlGovernanceCompatibility.MissingRelationAsync(conn, sql, _logger))
            {
                return 0m;
            }
            await using var cmd = conn.Command(KoreDb.Sql(sql, null, "korenet_fabric"));
            foreach (var (name, value) in parameters) cmd.AddParam(name, value);
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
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

<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
public sealed class SqlServerExposureProvider : IExposureProvider
{
    private readonly string _connectionString;
    private readonly ILogger<SqlServerExposureProvider> _logger;

    public SqlServerExposureProvider(string connectionString, ILogger<SqlServerExposureProvider> logger)
========
public sealed class SqlExposureProvider : IExposureProvider
{
    private readonly string _connectionString;
    private readonly ILogger<SqlExposureProvider> _logger;

    public SqlExposureProvider(string connectionString, ILogger<SqlExposureProvider> logger)
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
    {
        _connectionString = connectionString;
        _logger = logger;
    }

    public async Task<decimal> GetCounterpartyExposureAsync(string counterpartyId, string currency, CancellationToken ct = default)
    {
        return await QueryDecimalAsync(
            "SELECT COALESCE(SUM(amount), 0) FROM active_exposures WHERE counterparty_id = @cpId AND currency = @currency",
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            new SqlParameter("@cpId", counterpartyId),
            new SqlParameter("@currency", currency));
========
            ("@cpId", counterpartyId),
            ("@currency", currency));
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
    }

    public async Task<decimal> GetCounterpartyExposureLimitAsync(string counterpartyId, string currency, CancellationToken ct = default)
    {
        return await QueryDecimalAsync(
            "SELECT COALESCE(max_exposure, 0) FROM counterparty_limits WHERE counterparty_id = @cpId AND currency = @currency AND is_active = true",
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            new SqlParameter("@cpId", counterpartyId),
            new SqlParameter("@currency", currency));
========
            ("@cpId", counterpartyId),
            ("@currency", currency));
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
    }

    public async Task<decimal> GetSystemicExposureAsync(string currency, CancellationToken ct = default)
    {
        return await QueryDecimalAsync(
            "SELECT COALESCE(SUM(amount), 0) FROM active_exposures WHERE currency = @currency",
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            new SqlParameter("@currency", currency));
========
            ("@currency", currency));
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
    }

    public async Task<decimal> GetSystemicExposureLimitAsync(string currency, CancellationToken ct = default)
    {
        return await QueryDecimalAsync(
            "SELECT COALESCE(max_systemic_exposure, 0) FROM systemic_limits WHERE currency = @currency AND is_active = true",
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            new SqlParameter("@currency", currency));
========
            ("@currency", currency));
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
    }

    public async Task<decimal> GetCapitalAdequacyRatioAsync(string currency, CancellationToken ct = default)
    {
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
        var capital = await SqlServerGovernanceCompatibility.QueryVaultBalanceSumAsync(_connectionString, _logger, currency, new[] { "CAPITAL", "TIER1", "TIER2" }, ct);
        var riskWeightedAssets = await QueryDecimalAsync(
            "SELECT COALESCE(SUM(risk_weighted_amount), 1) FROM risk_weighted_assets WHERE currency = @currency",
            new SqlParameter("@currency", currency));
========
        var capital = await SqlGovernanceCompatibility.QueryVaultBalanceSumAsync(_connectionString, _logger, currency, new[] { "CAPITAL", "TIER1", "TIER2" }, ct);
        var riskWeightedAssets = await QueryDecimalAsync(
            "SELECT COALESCE(SUM(risk_weighted_amount), 1) FROM risk_weighted_assets WHERE currency = @currency",
            ("@currency", currency));
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
        return riskWeightedAssets > 0 ? capital / riskWeightedAssets : 1.0m;
    }

    public async Task<decimal> GetCreditLineAvailableAsync(string counterpartyId, string currency, CancellationToken ct = default)
    {
        return await QueryDecimalAsync(
            "SELECT COALESCE(available_amount, 0) FROM credit_lines WHERE counterparty_id = @cpId AND currency = @currency AND is_active = true ORDER BY updated_at DESC LIMIT 1",
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            new SqlParameter("@cpId", counterpartyId),
            new SqlParameter("@currency", currency));
========
            ("@cpId", counterpartyId),
            ("@currency", currency));
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
    }

    public async Task<decimal> GetCreditLineLimitAsync(string counterpartyId, string currency, CancellationToken ct = default)
    {
        return await QueryDecimalAsync(
            "SELECT COALESCE(max_amount, 0) FROM credit_lines WHERE counterparty_id = @cpId AND currency = @currency AND is_active = true ORDER BY updated_at DESC LIMIT 1",
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            new SqlParameter("@cpId", counterpartyId),
            new SqlParameter("@currency", currency));
    }

    private async Task<decimal> QueryDecimalAsync(string sql, params SqlParameter[] parameters)
========
            ("@cpId", counterpartyId),
            ("@currency", currency));
    }

    private async Task<decimal> QueryDecimalAsync(string sql, params (string Name, object? Value)[] parameters)
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
    {
        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync();
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            await using var cmd = conn.Command(KoreDb.Sql(sql, sourceDb: "korenet_fabric"));
            foreach (var p in parameters) cmd.Parameters.Add(p);
========
            if (await SqlGovernanceCompatibility.MissingRelationAsync(conn, sql, _logger))
            {
                return 0m;
            }
            await using var cmd = conn.Command(KoreDb.Sql(sql, null, "korenet_fabric"));
            foreach (var (name, value) in parameters) cmd.AddParam(name, value);
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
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

<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
public sealed class SqlServerLedgerIntegrityProvider : ILedgerIntegrityProvider
{
    private readonly string _connectionString;
    private readonly ILogger<SqlServerLedgerIntegrityProvider> _logger;

    public SqlServerLedgerIntegrityProvider(string connectionString, ILogger<SqlServerLedgerIntegrityProvider> logger)
========
public sealed class SqlLedgerIntegrityProvider : ILedgerIntegrityProvider
{
    private readonly string _connectionString;
    private readonly ILogger<SqlLedgerIntegrityProvider> _logger;

    public SqlLedgerIntegrityProvider(string connectionString, ILogger<SqlLedgerIntegrityProvider> logger)
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
    {
        _connectionString = connectionString;
        _logger = logger;
    }

    public async Task<bool> IsLedgerCoherentAsync(string ledgerId, CancellationToken ct = default)
    {
        if (await RelationExistsAsync("public", "settlement_summary", ct))
        {
            var debits = await QueryDecimalAsync(
                "SELECT COALESCE(SUM(total_debits), 0) FROM public.settlement_summary WHERE settlement_id = @ledgerId OR execution_id = @ledgerId",
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
                new SqlParameter("@ledgerId", ledgerId));
            var credits = await QueryDecimalAsync(
                "SELECT COALESCE(SUM(total_credits), 0) FROM public.settlement_summary WHERE settlement_id = @ledgerId OR execution_id = @ledgerId",
                new SqlParameter("@ledgerId", ledgerId));
========
                ("@ledgerId", ledgerId));
            var credits = await QueryDecimalAsync(
                "SELECT COALESCE(SUM(total_credits), 0) FROM public.settlement_summary WHERE settlement_id = @ledgerId OR execution_id = @ledgerId",
                ("@ledgerId", ledgerId));
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
            return Math.Abs(debits - credits) < 0.01m;
        }

        if (await RelationExistsAsync("public", "ledger_entries", ct))
        {
            if (!await ColumnExistsAsync("public", "ledger_entries", "entry_type", ct))
            {
                _logger.LogDebug("LedgerIntegrityProvider: ledger_entries exists but lacks entry_type column; treating coherence as indeterminate");
                return true;
            }
            var debits = await QueryDecimalAsync(
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
                "SELECT COALESCE(SUM(CASE WHEN entry_type IN ('DEBIT', 'DR') THEN amount ELSE 0 END), 0) FROM public.ledger_entries WHERE transaction_id = @ledgerId OR correlation_id = @ledgerId",
                new SqlParameter("@ledgerId", ledgerId));
            var credits = await QueryDecimalAsync(
                "SELECT COALESCE(SUM(CASE WHEN entry_type IN ('CREDIT', 'CR') THEN amount ELSE 0 END), 0) FROM public.ledger_entries WHERE transaction_id = @ledgerId OR correlation_id = @ledgerId",
                new SqlParameter("@ledgerId", ledgerId));
========
                "SELECT COALESCE(SUM(CASE WHEN entry_type IN ('DEBIT', 'DR') THEN amount ELSE 0 END), 0) FROM ledger.ledger_entries WHERE transaction_id = @ledgerId OR correlation_id = @ledgerId",
                ("@ledgerId", ledgerId));
            var credits = await QueryDecimalAsync(
                "SELECT COALESCE(SUM(CASE WHEN entry_type IN ('CREDIT', 'CR') THEN amount ELSE 0 END), 0) FROM ledger.ledger_entries WHERE transaction_id = @ledgerId OR correlation_id = @ledgerId",
                ("@ledgerId", ledgerId));
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
            return Math.Abs(debits - credits) < 0.01m;
        }

        _logger.LogDebug("LedgerIntegrityProvider: No compatible ledger relation found for {LedgerId}; treating coherence as indeterminate", ledgerId);
        return true;
    }

    public async Task<bool> HasDuplicateSettlementAttemptAsync(string transactionId, string? uetr, CancellationToken ct = default)
    {
        if (!await RelationExistsAsync(null, "settlement_attempts", ct))
        {
            return false;
        }

        var count = await QueryDecimalAsync(
            "SELECT COUNT(*) FROM settlement_attempts WHERE transaction_id = @txId AND (uetr = @uetr OR @uetr IS NULL) GROUP BY transaction_id HAVING COUNT(*) > 1",
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            new SqlParameter("@txId", transactionId),
            new SqlParameter("@uetr", (object?)uetr ?? DBNull.Value));
========
            ("@txId", transactionId),
            ("@uetr", (object?)uetr ?? DBNull.Value));
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
        return count > 0;
    }

    public async Task<bool> IsSettlementStateConsistentAsync(string transactionId, CancellationToken ct = default)
    {
        if (!await RelationExistsAsync(null, "transaction_legs", ct))
        {
            return true;
        }

        // Check that debit and credit sides have the same settlement state
        var states = await QueryDecimalAsync(
            "SELECT COUNT(DISTINCT settlement_status) FROM transaction_legs WHERE transaction_id = @txId",
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            new SqlParameter("@txId", transactionId));
========
            ("@txId", transactionId));
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
        return states <= 1; // All legs should have the same state
    }

    public async Task<bool> HasContradictoryStateAsync(string transactionId, CancellationToken ct = default)
    {
        if (!await RelationExistsAsync(null, "transaction_legs", ct))
        {
            return false;
        }

        // Check for contradictory states (e.g., debit settled but credit rejected)
        var contradictions = await QueryDecimalAsync(
            "SELECT COUNT(*) FROM transaction_legs t1 INNER JOIN transaction_legs t2 ON t1.transaction_id = t2.transaction_id " +
            "WHERE t1.transaction_id = @txId AND t1.leg_type = 'DEBIT' AND t2.leg_type = 'CREDIT' " +
            "AND t1.settlement_status = 'SETTLED' AND t2.settlement_status = 'REJECTED'",
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            new SqlParameter("@txId", transactionId));
========
            ("@txId", transactionId));
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
        return contradictions > 0;
    }

    public async Task<bool> IsReentrantExecutionAsync(string transactionId, string idempotencyKey, CancellationToken ct = default)
    {
        if (!await RelationExistsAsync(null, "execution_log", ct))
        {
            return false;
        }

        var count = await QueryDecimalAsync(
            "SELECT COUNT(*) FROM execution_log WHERE transaction_id = @txId AND idempotency_key = @key AND status = 'COMPLETED'",
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            new SqlParameter("@txId", transactionId),
            new SqlParameter("@key", idempotencyKey));
========
            ("@txId", transactionId),
            ("@key", idempotencyKey));
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
        return count > 0;
    }

    public async Task<string> GetSettlementStatusAsync(string transactionId, CancellationToken ct = default)
    {
        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync();

            var settlementViewStatus = await QueryOptionalStringAsync(
                conn,
                "settlement",
                "payment_status_view",
                new[] { "settlement_status", "current_state", "payment_id", "kore_id", "refreshed_at" },
                "SELECT COALESCE(settlement_status, current_state, 'UNKNOWN') " +
                "FROM settlement.payment_status_view " +
                "WHERE CAST(payment_id AS varchar(256)) = @txId OR CAST(kore_id AS varchar(256)) = @txId " +
                "ORDER BY refreshed_at DESC LIMIT 1",
                ct,
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
                new SqlParameter("@txId", transactionId));
========
                ("@txId", transactionId));
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
            if (!string.IsNullOrWhiteSpace(settlementViewStatus))
            {
                return settlementViewStatus;
            }

            var settlementTransactionStatus = await QueryOptionalStringAsync(
                conn,
                null,
                "settlement_transactions",
                new[] { "status", "payment_id", "settlement_reference" },
                "SELECT COALESCE(status, 'UNKNOWN') FROM settlement_transactions " +
                "WHERE payment_id = @txId OR settlement_reference = @txId " +
                "ORDER BY COALESCE(settled_at, posted_at, reconciled_at, created_at) DESC LIMIT 1",
                ct,
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
                new SqlParameter("@txId", transactionId));
========
                ("@txId", transactionId));
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
            if (!string.IsNullOrWhiteSpace(settlementTransactionStatus))
            {
                return settlementTransactionStatus;
            }

            var ledgerFinalityStatus = await QueryOptionalStringAsync(
                conn,
                "ledger_finality",
                "transactions",
                new[] { "CurrentState", "Id", "KoreId", "CreatedAt" },
                "SELECT COALESCE(CAST(\"CurrentState\" AS varchar(256)), 'UNKNOWN') FROM ledger_finality.transactions " +
                "WHERE CAST(\"Id\" AS varchar(256)) = @txId OR \"KoreId\" = @txId " +
                "ORDER BY \"CreatedAt\" DESC LIMIT 1",
                ct,
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
                new SqlParameter("@txId", transactionId));
========
                ("@txId", transactionId));
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
            if (!string.IsNullOrWhiteSpace(ledgerFinalityStatus))
            {
                return NormalizeLedgerFinalityStatus(ledgerFinalityStatus);
            }

            return "UNKNOWN";
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "LedgerIntegrityProvider: Failed to get settlement status for {TxId}", transactionId);
            return "UNKNOWN";
        }
    }

    private async Task<bool> RelationExistsAsync(string? schema, string relation, CancellationToken ct)
    {
        var cacheKey = SqlGovernanceCompatibility.SchemaCacheKey(_connectionString, "rel", schema, relation);
        if (KoreDb.TryGetCachedSchemaCheck(cacheKey, out var cached))
        {
            return cached;
        }

        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync(ct);
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            await using var cmd = conn.Command(KoreDb.Sql(
                "SELECT CASE WHEN OBJECT_ID(@qualifiedName) IS NOT NULL THEN CAST(1 AS bit) ELSE CAST(0 AS bit) END", sourceDb: "korenet_fabric"));
            cmd.AddParam("@qualifiedName", schema is null ? relation : $"{schema}.{relation}");
            var result = await cmd.ExecuteScalarAsync(ct);
            return result is bool exists && exists;
========
            var exists = await KoreDb.RelationExistsAsync(conn, schema, relation, ct);
            KoreDb.CacheSchemaCheck(cacheKey, exists);
            return exists;
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
        }
        catch (Exception ex)
        {
            _logger.LogDebug(ex, "LedgerIntegrityProvider: Failed relation existence check for {Schema}.{Relation}", schema ?? "<search_path>", relation);
            return false;
        }
    }

    private async Task<string?> QueryOptionalStringAsync(
        DbConnection conn,
        string? schema,
        string relation,
        string[] requiredColumns,
        string sql,
        CancellationToken ct,
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
        params SqlParameter[] parameters)
========
        params (string Name, object? Value)[] parameters)
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
    {
        if (!await RelationExistsAsync(schema, relation, ct))
        {
            return null;
        }

        // A relation can exist while the columns this query names do not. Checking only the
        // relation raised 42703 (undefined_column) instead of falling through to the next source.
        foreach (var column in requiredColumns)
        {
            if (!await ColumnExistsAsync(schema, relation, column, ct))
            {
                _logger.LogDebug(
                    "LedgerIntegrityProvider: {Schema}.{Relation} lacks column {Column}; skipping this source",
                    schema ?? "<search_path>", relation, column);
                return null;
            }
        }

<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
        await using var cmd = conn.Command(KoreDb.Sql(sql, sourceDb: "korenet_fabric"));
        foreach (var parameter in parameters)
========
        await using var cmd = conn.Command(KoreDb.Sql(sql, null, "korenet_fabric"));
        foreach (var (name, value) in parameters)
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
        {
            cmd.AddParam(name, value);
        }

        var result = await cmd.ExecuteScalarAsync(ct);
        return result == null || result == DBNull.Value ? null : result.ToString();
    }

    private static string NormalizeLedgerFinalityStatus(string status)
    {
        if (int.TryParse(status, NumberStyles.Integer, CultureInfo.InvariantCulture, out var numericStatus))
        {
            return numericStatus switch
            {
                0 => "PENDING",
                1 => "DISPATCHED",
                2 => "SETTLED",
                3 => "FINAL",
                4 => "REJECTED",
                _ => "UNKNOWN"
            };
        }

        return status;
    }

    private async Task<bool> ColumnExistsAsync(string? schema, string table, string column, CancellationToken ct)
    {
        var cacheKey = SqlGovernanceCompatibility.SchemaCacheKey(_connectionString, "col", schema, table, column);
        if (KoreDb.TryGetCachedSchemaCheck(cacheKey, out var cached))
        {
            return cached;
        }

        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync(ct);
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            await using var cmd = conn.Command(KoreDb.Sql(
                "SELECT CASE WHEN EXISTS (SELECT 1 FROM information_schema.columns " +
                "WHERE table_name = @table AND column_name = @column " +
                "AND (@schema IS NULL OR table_schema = @schema) " +
                "AND table_schema NOT IN ('pg_catalog', 'information_schema')) " +
                "THEN CAST(1 AS bit) ELSE CAST(0 AS bit) END", sourceDb: "korenet_fabric"));
            cmd.AddParam("@table", table);
            cmd.AddParam("@column", column);
            cmd.AddParam("@schema", (object?)schema ?? DBNull.Value);
            var result = await cmd.ExecuteScalarAsync(ct);
            return result is bool exists && exists;
========
            var exists = await KoreDb.ColumnExistsAsync(conn, schema, table, column, ct);
            KoreDb.CacheSchemaCheck(cacheKey, exists);
            return exists;
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
        }
        catch (Exception ex)
        {
            _logger.LogDebug(ex, "LedgerIntegrityProvider: Failed column existence check for {Schema}.{Table}.{Column}", schema ?? "<search_path>", table, column);
            return false;
        }
    }

<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
    private async Task<decimal> QueryDecimalAsync(string sql, params SqlParameter[] parameters)
========
    private async Task<decimal> QueryDecimalAsync(string sql, params (string Name, object? Value)[] parameters)
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
    {
        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync();
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            await using var cmd = conn.Command(KoreDb.Sql(sql, sourceDb: "korenet_fabric"));
            foreach (var p in parameters) cmd.Parameters.Add(p);
========
            if (await SqlGovernanceCompatibility.MissingRelationAsync(conn, sql, _logger))
            {
                return 0m;
            }
            await using var cmd = conn.Command(KoreDb.Sql(sql, null, "korenet_fabric"));
            foreach (var (name, value) in parameters) cmd.AddParam(name, value);
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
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

<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
public sealed class SqlServerSettlementRiskProvider : ISettlementRiskProvider
{
    private readonly string _connectionString;
    private readonly ILogger<SqlServerSettlementRiskProvider> _logger;

    public SqlServerSettlementRiskProvider(string connectionString, ILogger<SqlServerSettlementRiskProvider> logger)
========
public sealed class SqlSettlementRiskProvider : ISettlementRiskProvider
{
    private readonly string _connectionString;
    private readonly ILogger<SqlSettlementRiskProvider> _logger;

    public SqlSettlementRiskProvider(string connectionString, ILogger<SqlSettlementRiskProvider> logger)
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
    {
        _connectionString = connectionString;
        _logger = logger;
    }

    public async Task<decimal> GetSettlementRiskScoreAsync(string settlementMethod, string currency, decimal amount, CancellationToken ct = default)
    {
        // Base risk from settlement method configuration
        var baseRisk = await QueryDecimalAsync(
            "SELECT COALESCE(base_risk_score, 0.5) FROM settlement_methods WHERE method_code = @method AND is_active = true",
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            new SqlParameter("@method", settlementMethod));
========
            ("@method", settlementMethod));
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs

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
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            new SqlParameter("@method", settlementMethod),
            new SqlParameter("@corridor", corridorCode));
========
            ("@method", settlementMethod),
            ("@corridor", corridorCode));
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
        return count > 0;
    }

    public async Task<decimal> GetFinalSettlementIntegrityScoreAsync(string transactionId, CancellationToken ct = default)
    {
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
        if (!await SqlServerGovernanceCompatibility.RelationExistsAsync(_connectionString, _logger, "transaction_legs", ct))
========
        if (!await SqlGovernanceCompatibility.RelationExistsAsync(_connectionString, _logger, "transaction_legs", ct))
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
        {
            return 0m;
        }

        // Check settlement integrity: all legs settled, no contradictions, audit complete
        var totalLegs = await QueryDecimalAsync(
            "SELECT COUNT(*) FROM transaction_legs WHERE transaction_id = @txId",
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            new SqlParameter("@txId", transactionId));
        var settledLegs = await QueryDecimalAsync(
            "SELECT COUNT(*) FROM transaction_legs WHERE transaction_id = @txId AND settlement_status = 'SETTLED'",
            new SqlParameter("@txId", transactionId));
        decimal auditComplete = 0m;
        if (await SqlServerGovernanceCompatibility.RelationExistsAsync(_connectionString, _logger, "audit_entries", ct)
========
            ("@txId", transactionId));
        var settledLegs = await QueryDecimalAsync(
            "SELECT COUNT(*) FROM transaction_legs WHERE transaction_id = @txId AND settlement_status = 'SETTLED'",
            ("@txId", transactionId));
        decimal auditComplete = 0m;
        if (await SqlGovernanceCompatibility.RelationExistsAsync(_connectionString, _logger, "audit_entries", ct)
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
            && await ColumnExistsInSchemaAsync("audit_entries", "entry_type", ct))
        {
            auditComplete = await QueryDecimalAsync(
                "SELECT COUNT(*) FROM audit_entries WHERE transaction_id = @txId AND entry_type = 'SETTLEMENT_CONFIRMATION'",
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
                new SqlParameter("@txId", transactionId));
========
                ("@txId", transactionId));
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
        }

        if (totalLegs == 0) return 100m;
        var legScore = settledLegs / totalLegs;
        var auditScore = auditComplete > 0 ? 1.0m : 0.0m;
        return ((legScore * 0.7m) + (auditScore * 0.3m)) * 100m;
    }

    private async Task<bool> ColumnExistsInSchemaAsync(string table, string column, CancellationToken ct)
    {
        var cacheKey = SqlGovernanceCompatibility.SchemaCacheKey(_connectionString, "col", null, table, column);
        if (KoreDb.TryGetCachedSchemaCheck(cacheKey, out var cached))
        {
            return cached;
        }

        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync(ct);
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            await using var cmd = conn.Command(KoreDb.Sql(
                "SELECT CASE WHEN EXISTS (SELECT 1 FROM information_schema.columns " +
                "WHERE table_name = @table AND column_name = @column " +
                "AND table_schema NOT IN ('pg_catalog', 'information_schema')) " +
                "THEN CAST(1 AS bit) ELSE CAST(0 AS bit) END", sourceDb: "korenet_fabric"));
            cmd.AddParam("@table", table);
            cmd.AddParam("@column", column);
            var result = await cmd.ExecuteScalarAsync(ct);
            return result is bool exists && exists;
========
            var exists = await KoreDb.ColumnExistsAsync(conn, null, table, column, ct);
            KoreDb.CacheSchemaCheck(cacheKey, exists);
            return exists;
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
        }
        catch (Exception ex)
        {
            _logger.LogDebug(ex, "SettlementRiskProvider: Failed column existence check for {Table}.{Column}", table, column);
            return false;
        }
    }

<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
    private async Task<decimal> QueryDecimalAsync(string sql, params SqlParameter[] parameters)
========
    private async Task<decimal> QueryDecimalAsync(string sql, params (string Name, object? Value)[] parameters)
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
    {
        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync();
<<<<<<<< HEAD:KoreNet.Governance/Providers/SqlServerGovernanceProviders.cs
            await using var cmd = conn.Command(KoreDb.Sql(sql, sourceDb: "korenet_fabric"));
            foreach (var p in parameters) cmd.Parameters.Add(p);
========
            if (await SqlGovernanceCompatibility.MissingRelationAsync(conn, sql, _logger))
            {
                return 0m;
            }
            await using var cmd = conn.Command(KoreDb.Sql(sql, null, "korenet_fabric"));
            foreach (var (name, value) in parameters) cmd.AddParam(name, value);
>>>>>>>> origin/main:KoreNet.Governance/Providers/SqlGovernanceProviders.cs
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
