using KoreNetMobileApp.Models;

namespace KoreNetMobileApp.Services;

public class VaultService : IVaultService
{
    private readonly IKoreNetApiService _apiService;

    public VaultService(IKoreNetApiService apiService)
    {
        _apiService = apiService;
    }

    public async Task<List<Vault>> GetAllVaultsAsync()
    {
        var response = await _apiService.GetVaultsAsync();
        return response.Success && response.Data != null ? response.Data : new List<Vault>();
    }

    public async Task<Vault?> GetVaultByIdAsync(Guid vaultId)
    {
        var response = await _apiService.GetVaultByIdAsync(vaultId);
        return response.Success ? response.Data : null;
    }

    public async Task<Vault?> CreateVaultAsync(string name, string currency)
    {
        return await Task.FromResult<Vault?>(null);
    }

    public async Task<bool> UpdateVaultAsync(Vault vault)
    {
        return await Task.FromResult(false);
    }

    public async Task<decimal> GetVaultBalanceAsync(Guid vaultId)
    {
        var vault = await GetVaultByIdAsync(vaultId);
        return vault?.Balance ?? 0;
    }

    public async Task<bool> FundVaultAsync(Guid vaultId, decimal amount, string currency)
    {
        return await Task.FromResult(false);
    }
}
