using KoreNetMobileApp.Models;
using KoreNetMobileApp.Services.Api;

namespace KoreNetMobileApp.Services;

/// <summary>
/// Vault operations over the typed API surface. A null balance is returned
/// rather than 0 when the backend cannot be reached — displaying a fabricated
/// zero is worse than displaying "unavailable".
/// </summary>
public class VaultService : IVaultService
{
    private readonly IKoreNetApiService _apiService;

    public VaultService(IKoreNetApiService apiService)
    {
        _apiService = apiService;
    }

    public async Task<List<Vault>> GetAllVaultsAsync(CancellationToken cancellationToken = default)
    {
        var result = await _apiService.GetVaultsAsync(cancellationToken);
        if (!result.Success || result.Data?.Vaults is null)
            throw new InvalidOperationException(result.Error?.UserMessage ?? "Vaults unavailable.");
        return result.Data.Vaults;
    }

    public async Task<Vault?> GetVaultByIdAsync(string vaultId, CancellationToken cancellationToken = default)
    {
        var result = await _apiService.GetVaultByIdAsync(vaultId, cancellationToken);
        return result.Success ? result.Data : null;
    }

    public Task<ApiResult<Vault>> CreateVaultAsync(string name, string currency, string idempotencyScope,
        CancellationToken cancellationToken = default) =>
        _apiService.CreateVaultAsync(name, currency, idempotencyScope, cancellationToken);

    public Task<ApiResult<object>> FundVaultAsync(string vaultId, decimal amount, string currency,
        string idempotencyScope, CancellationToken cancellationToken = default) =>
        _apiService.FundVaultAsync(vaultId, amount, currency, idempotencyScope, cancellationToken);

    /// <summary>Null = unavailable; never a fabricated balance.</summary>
    public async Task<decimal?> GetVaultBalanceAsync(string vaultId, CancellationToken cancellationToken = default)
    {
        var vault = await GetVaultByIdAsync(vaultId, cancellationToken);
        return vault?.Balance;
    }
}
