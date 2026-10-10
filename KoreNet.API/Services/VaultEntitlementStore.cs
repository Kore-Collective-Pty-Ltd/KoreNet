using System.Data.Common;
using KoreNet.Common.Persistence;

namespace KoreNet.API.Services;

/// <summary>
/// Authoritative record of which principal, in which tenant, may draw on which treasury vault.
/// Absence of a matching active grant is a denial: the store never infers entitlement.
/// </summary>
public interface IVaultEntitlementStore
{
    Task<bool> IsEntitledAsync(
        string tenantId, string principalId, string vaultId, decimal amount, string currency,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Whether a vault is permitted to pay a destination account at all. This is a standing
    /// control over the destination, distinct from who may draw on the vault.
    /// </summary>
    Task<bool> IsBeneficiaryAllowedAsync(
        string tenantId, string vaultId, string beneficiaryAccount, string currency,
        CancellationToken cancellationToken = default);
}

/// <summary>
/// PostgreSQL-backed entitlements. Reads are parameterized and read-only; infrastructure
/// failures propagate rather than being reported as a clean denial.
/// </summary>
public sealed class PostgresVaultEntitlementStore : IVaultEntitlementStore
{
    // The consolidated estate migrated public.* in korenet_fabric to fabric.* in KoreNetProd.
    private const string SourceDb = "korenet_fabric";

    private const string Sql = """
        SELECT 1
        FROM treasury_vault_entitlements
        WHERE tenant_id = @tenant
          AND principal_id = @principal
          AND vault_id = @vault
          AND currency = @currency
          AND is_active = true
          AND max_amount >= @amount
          AND (expires_at_utc IS NULL OR expires_at_utc > now())
        LIMIT 1
        """;

    private const string BeneficiarySql = """
        SELECT 1
        FROM treasury_vault_beneficiaries
        WHERE tenant_id = @tenant
          AND vault_id = @vault
          AND beneficiary_account = @beneficiary
          AND currency = @currency
          AND is_active = true
          AND (expires_at_utc IS NULL OR expires_at_utc > now())
        LIMIT 1
        """;

    private readonly string _connectionString;
    private readonly ILogger<PostgresVaultEntitlementStore> _logger;

    public PostgresVaultEntitlementStore(string connectionString, ILogger<PostgresVaultEntitlementStore> logger)
    {
        _connectionString = connectionString ?? throw new ArgumentNullException(nameof(connectionString));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public async Task<bool> IsEntitledAsync(
        string tenantId, string principalId, string vaultId, decimal amount, string currency,
        CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(tenantId) || string.IsNullOrWhiteSpace(principalId)
            || string.IsNullOrWhiteSpace(vaultId) || string.IsNullOrWhiteSpace(currency) || amount <= 0)
            return false;

        await using var connection = KoreDb.CreateResolved(_connectionString);
        await connection.OpenAsync(cancellationToken);
        await using var transaction = await connection.BeginTransactionAsync(cancellationToken);
        var isSqlServer = KoreDb.IsSqlServer(KoreDb.Provider());
        if (!await KoreDb.RelationExistsAsync(
                connection, isSqlServer ? "fabric" : "public", "treasury_vault_entitlements",
                cancellationToken, transaction))
            return false;
        if (!isSqlServer)
        {
            await using (var readOnly = connection.Command("SET TRANSACTION READ ONLY", transaction))
                await readOnly.ExecuteNonQueryAsync(cancellationToken);
        }

        await using var command = connection.Command(KoreDb.Sql(Sql, null, SourceDb), transaction);
        command.AddParam("tenant", tenantId);
        command.AddParam("principal", principalId);
        command.AddParam("vault", vaultId);
        command.AddParam("currency", currency);
        command.AddParam("amount", amount);

        var entitled = await command.ExecuteScalarAsync(cancellationToken) != null;
        await transaction.RollbackAsync(cancellationToken);

        if (!entitled)
            _logger.LogWarning(
                "No active vault entitlement for principal in tenant {TenantId} over vault {VaultId} in {Currency}.",
                tenantId, vaultId, currency);
        return entitled;
    }

    public async Task<bool> IsBeneficiaryAllowedAsync(
        string tenantId, string vaultId, string beneficiaryAccount, string currency,
        CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(tenantId) || string.IsNullOrWhiteSpace(vaultId)
            || string.IsNullOrWhiteSpace(beneficiaryAccount) || string.IsNullOrWhiteSpace(currency))
            return false;

        await using var connection = KoreDb.CreateResolved(_connectionString);
        await connection.OpenAsync(cancellationToken);
        await using var transaction = await connection.BeginTransactionAsync(cancellationToken);
        var isSqlServer = KoreDb.IsSqlServer(KoreDb.Provider());
        if (!await KoreDb.RelationExistsAsync(
                connection, isSqlServer ? "fabric" : "public", "treasury_vault_beneficiaries",
                cancellationToken, transaction))
            return false;
        if (!isSqlServer)
        {
            await using (var readOnly = connection.Command("SET TRANSACTION READ ONLY", transaction))
                await readOnly.ExecuteNonQueryAsync(cancellationToken);
        }

        await using var command = connection.Command(KoreDb.Sql(BeneficiarySql, null, SourceDb), transaction);
        command.AddParam("tenant", tenantId);
        command.AddParam("vault", vaultId);
        command.AddParam("beneficiary", beneficiaryAccount);
        command.AddParam("currency", currency);

        var allowed = await command.ExecuteScalarAsync(cancellationToken) != null;
        await transaction.RollbackAsync(cancellationToken);

        if (!allowed)
            _logger.LogWarning(
                "Vault {VaultId} in tenant {TenantId} is not permitted to pay the requested destination in {Currency}.",
                vaultId, tenantId, currency);
        return allowed;
    }
}
