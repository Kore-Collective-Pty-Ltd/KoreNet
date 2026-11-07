using Microsoft.Data.SqlClient;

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
/// SQL Server-backed entitlements (formerly PostgreSQL). Reads are parameterized and read-only; infrastructure
/// failures propagate rather than being reported as a clean denial.
/// </summary>
public sealed class PostgresVaultEntitlementStore : IVaultEntitlementStore
{
    private const string Sql = """
        SELECT TOP 1 1
        FROM treasury_vault_entitlements
        WHERE tenant_id = @tenant
          AND principal_id = @principal
          AND vault_id = @vault
          AND currency = @currency
          AND is_active = 1
          AND max_amount >= @amount
          AND (expires_at_utc IS NULL OR expires_at_utc > SYSUTCDATETIME())
        """;

    private const string BeneficiarySql = """
        SELECT TOP 1 1
        FROM treasury_vault_beneficiaries
        WHERE tenant_id = @tenant
          AND vault_id = @vault
          AND beneficiary_account = @beneficiary
          AND currency = @currency
          AND is_active = 1
          AND (expires_at_utc IS NULL OR expires_at_utc > SYSUTCDATETIME())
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

        await using var connection = new SqlConnection(_connectionString);
        await connection.OpenAsync(cancellationToken);
        await using var transaction = (SqlTransaction)await connection.BeginTransactionAsync(cancellationToken);
        await using (var readOnly = new SqlCommand("SET TRANSACTION ISOLATION LEVEL READ COMMITTED", connection, transaction))
            await readOnly.ExecuteNonQueryAsync(cancellationToken);

        await using var command = new SqlCommand(Sql, connection, transaction);
        command.Parameters.AddWithValue("tenant", tenantId);
        command.Parameters.AddWithValue("principal", principalId);
        command.Parameters.AddWithValue("vault", vaultId);
        command.Parameters.AddWithValue("currency", currency);
        command.Parameters.AddWithValue("amount", amount);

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

        await using var connection = new SqlConnection(_connectionString);
        await connection.OpenAsync(cancellationToken);
        await using var transaction = (SqlTransaction)await connection.BeginTransactionAsync(cancellationToken);
        await using (var readOnly = new SqlCommand("SET TRANSACTION ISOLATION LEVEL READ COMMITTED", connection, transaction))
            await readOnly.ExecuteNonQueryAsync(cancellationToken);

        await using var command = new SqlCommand(BeneficiarySql, connection, transaction);
        command.Parameters.AddWithValue("tenant", tenantId);
        command.Parameters.AddWithValue("vault", vaultId);
        command.Parameters.AddWithValue("beneficiary", beneficiaryAccount);
        command.Parameters.AddWithValue("currency", currency);

        var allowed = await command.ExecuteScalarAsync(cancellationToken) != null;
        await transaction.RollbackAsync(cancellationToken);

        if (!allowed)
            _logger.LogWarning(
                "Vault {VaultId} in tenant {TenantId} is not permitted to pay the requested destination in {Currency}.",
                vaultId, tenantId, currency);
        return allowed;
    }
}
