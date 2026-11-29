using KoreNetMobileApp.Models;
using KoreNetMobileApp.Services.Api;

namespace KoreNetMobileApp.Services;

public interface IVaultService
{
    Task<List<Vault>> GetAllVaultsAsync(CancellationToken cancellationToken = default);
    Task<Vault?> GetVaultByIdAsync(string vaultId, CancellationToken cancellationToken = default);
    Task<ApiResult<Vault>> CreateVaultAsync(string name, string currency, string idempotencyScope,
        CancellationToken cancellationToken = default);
    Task<ApiResult<object>> FundVaultAsync(string vaultId, decimal amount, string currency,
        string idempotencyScope, CancellationToken cancellationToken = default);
    Task<decimal?> GetVaultBalanceAsync(string vaultId, CancellationToken cancellationToken = default);
}
