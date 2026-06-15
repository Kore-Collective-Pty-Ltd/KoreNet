using System.Net.Http.Json;
using KoreNetMobileApp.Models;

namespace KoreNetMobileApp.Services;

public class VaultService : IVaultService
{
    private readonly IKoreNetApiService _apiService;
    private readonly HttpClient _httpClient;
    private readonly string _baseUrl;

    public VaultService(IKoreNetApiService apiService, HttpClient httpClient)
    {
        _apiService = apiService;
        _httpClient = httpClient;
        _baseUrl = Environment.GetEnvironmentVariable("KORENET_API_URL") ?? "https://api.korenet.cloud/api";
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
        try
        {
            var response = await _httpClient.PostAsJsonAsync($"{_baseUrl}/vault/create", new
            {
                Name = name,
                Currency = currency,
                CreatedAt = DateTime.UtcNow
            });
            if (response.IsSuccessStatusCode)
            {
                return await response.Content.ReadFromJsonAsync<Vault>();
            }
            return null;
        }
        catch
        {
            return null;
        }
    }

    public async Task<bool> UpdateVaultAsync(Vault vault)
    {
        try
        {
            var response = await _httpClient.PostAsJsonAsync($"{_baseUrl}/vault/{vault.Id}/update", vault);
            return response.IsSuccessStatusCode;
        }
        catch
        {
            return false;
        }
    }

    public async Task<decimal> GetVaultBalanceAsync(Guid vaultId)
    {
        var vault = await GetVaultByIdAsync(vaultId);
        return vault?.Balance ?? 0;
    }

    public async Task<bool> FundVaultAsync(Guid vaultId, decimal amount, string currency)
    {
        try
        {
            var response = await _httpClient.PostAsJsonAsync($"{_baseUrl}/vault/{vaultId}/fund", new
            {
                VaultId = vaultId,
                Amount = amount,
                Currency = currency,
                FundedAt = DateTime.UtcNow
            });
            return response.IsSuccessStatusCode;
        }
        catch
        {
            return false;
        }
    }
}
