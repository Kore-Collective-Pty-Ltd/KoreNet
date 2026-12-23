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
/// Azure SQL-backed entitlements. Reads are parameterized and read-only; infrastructure
/// failures propagate rather than being reported as a clean denial.
/// </summary>
public sealed class SqlVaultEntitlementStore : IVaultEntitlementStore
{
    // Native Azure SQL. Do not translate a second row limit into an existing TOP.
    private const string Sql = """
        SELECT TOP 1 1
        FROM fabric.treasury_vault_entitlements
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
        FROM fabric.treasury_vault_beneficiaries
        WHERE tenant_id = @tenant
          AND vault_id = @vault
          AND beneficiary_account = @beneficiary
          AND currency = @currency
          AND is_active = 1
          AND (expires_at_utc IS NULL OR expires_at_utc > SYSUTCDATETIME())
        """;
    private readonly string _connectionString;
    private readonly ILogger<SqlVaultEntitlementStore> _logger;
    public SqlVaultEntitlementStore(string connectionString, ILogger<SqlVaultEntitlementStore> logger)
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
        if (!await KoreDb.RelationExistsAsync(
                connection, "fabric", "treasury_vault_entitlements",
                cancellationToken, transaction))
            throw new InvalidOperationException("Vault permission source unavailable.");
        await using var command = connection.Command(Sql, transaction);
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
        if (!await KoreDb.RelationExistsAsync(
                connection, "fabric", "treasury_vault_beneficiaries",
                cancellationToken, transaction))
            throw new InvalidOperationException("Vault permission source unavailable.");
        await using var command = connection.Command(BeneficiarySql, transaction);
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
