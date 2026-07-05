using KoreNetMobileApp.Models;

namespace KoreNetMobileApp.Services;

public interface IVaultService
{
    Task<List<Vault>> GetAllVaultsAsync();
    Task<Vault?> GetVaultByIdAsync(Guid vaultId);
    Task<Vault?> CreateVaultAsync(string name, string currency);
    Task<bool> UpdateVaultAsync(Vault vault);
    Task<decimal> GetVaultBalanceAsync(Guid vaultId);
    Task<bool> FundVaultAsync(Guid vaultId, decimal amount, string currency);
}
