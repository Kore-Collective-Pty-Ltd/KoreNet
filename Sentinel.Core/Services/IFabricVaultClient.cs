using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using System.Net.Http.Json;
using System.Text.Json;

namespace Sentinel.Core.Services;

public interface IFabricVaultClient
{
    Task<VaultBalanceResult> GetVaultBalanceAsync(string vaultId);
    Task<VaultUpdateResult> UpdateVaultBalanceAsync(string vaultId, decimal delta);
    Task<VaultInfoResult> GetVaultAsync(string vaultId);
}

public record VaultBalanceResult(bool Success, decimal Balance, string Currency, string? Error);
public record VaultUpdateResult(bool Success, string? Error);
public record VaultInfoResult(bool Found, string VaultId, decimal Balance, string Currency, string OwnerId, string? Error);

public class FabricVaultClient : IFabricVaultClient
{
    private readonly ILogger<FabricVaultClient> _logger;
    private readonly IAuditLogService _auditLogService;
    private readonly HttpClient _httpClient;
    private readonly string _fabricApiEndpoint;

    public FabricVaultClient(
        ILogger<FabricVaultClient> logger,
        IAuditLogService auditLogService,
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration)
    {
        _logger = logger;
        _auditLogService = auditLogService;
        _httpClient = httpClientFactory.CreateClient("FabricData");
        // PRODUCTION ENFORCEMENT: FabricData API endpoint must be explicitly configured
        _fabricApiEndpoint = configuration["FabricData:ApiEndpoint"] 
            ?? configuration["GrpcServices:FabricDataHttp"]
            ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: FabricData:ApiEndpoint or GrpcServices:FabricDataHttp must be configured."); // Production: operation guard
    }

    public async Task<VaultBalanceResult> GetVaultBalanceAsync(string vaultId)
    {
        try
        {
            _logger.LogInformation("Getting vault balance for {VaultId} from Fabric.Data", vaultId);
            
            var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/api/vault/{vaultId}/balance");
            
            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                _logger.LogWarning("Failed to get vault balance for {VaultId}: {StatusCode} - {Error}", 
                    vaultId, response.StatusCode, errorContent);
                return new VaultBalanceResult(false, 0, string.Empty, $"HTTP {response.StatusCode}: {errorContent}");
            }

            var result = await response.Content.ReadFromJsonAsync<VaultBalanceResponse>();
            
            if (result == null || !result.Success)
            {
                _logger.LogWarning("Failed to get vault balance for {VaultId}: {Error}", vaultId, result?.Error);
                return new VaultBalanceResult(false, 0, string.Empty, result?.Error ?? "Unknown error");
            }

            await _auditLogService.LogAsync("VAULT_BALANCE_RETRIEVED", 
                $"Retrieved balance for vault {vaultId}: {result.Balance} {result.Currency}", 
                "system");

            _logger.LogInformation("Retrieved vault balance for {VaultId}: {Balance} {Currency}", 
                vaultId, result.Balance, result.Currency);

            return new VaultBalanceResult(true, result.Balance, result.Currency ?? "EUR", null);
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "HTTP error getting vault balance for {VaultId}", vaultId);
            return new VaultBalanceResult(false, 0, string.Empty, $"HTTP error: {ex.Message}");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting vault balance for {VaultId}", vaultId);
            return new VaultBalanceResult(false, 0, string.Empty, ex.Message);
        }
    }

    public async Task<VaultUpdateResult> UpdateVaultBalanceAsync(string vaultId, decimal delta)
    {
        try
        {
            _logger.LogInformation("Updating vault balance for {VaultId} by {Delta}", vaultId, delta);
            
            var request = new { VaultId = vaultId, Delta = (double)delta };
            var response = await _httpClient.PostAsJsonAsync($"{_fabricApiEndpoint}/api/vault/{vaultId}/update", request);

            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                _logger.LogWarning("Failed to update vault balance for {VaultId}: {StatusCode} - {Error}", 
                    vaultId, response.StatusCode, errorContent);
                return new VaultUpdateResult(false, $"HTTP {response.StatusCode}: {errorContent}");
            }

            var result = await response.Content.ReadFromJsonAsync<VaultUpdateResponse>();

            if (result == null || !result.Success)
            {
                _logger.LogWarning("Failed to update vault balance for {VaultId}: {Error}", vaultId, result?.Error);
                return new VaultUpdateResult(false, result?.Error ?? "Unknown error");
            }

            await _auditLogService.LogAsync("VAULT_BALANCE_UPDATED", 
                $"Updated balance for vault {vaultId} by {delta}", 
                "system");

            _logger.LogInformation("Updated vault balance for {VaultId} by {Delta}", vaultId, delta);

            return new VaultUpdateResult(true, null);
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "HTTP error updating vault balance for {VaultId}", vaultId);
            return new VaultUpdateResult(false, $"HTTP error: {ex.Message}");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error updating vault balance for {VaultId}", vaultId);
            return new VaultUpdateResult(false, ex.Message);
        }
    }

    public async Task<VaultInfoResult> GetVaultAsync(string vaultId)
    {
        try
        {
            _logger.LogInformation("Getting vault info for {VaultId} from Fabric.Data", vaultId);
            
            var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/api/vault/{vaultId}");

            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                _logger.LogWarning("Failed to get vault info for {VaultId}: {StatusCode} - {Error}", 
                    vaultId, response.StatusCode, errorContent);
                return new VaultInfoResult(false, vaultId, 0, string.Empty, string.Empty, $"HTTP {response.StatusCode}: {errorContent}");
            }

            var result = await response.Content.ReadFromJsonAsync<VaultInfoResponse>();

            if (result == null || !result.Found)
            {
                _logger.LogWarning("Vault not found: {VaultId}", vaultId);
                return new VaultInfoResult(false, vaultId, 0, string.Empty, string.Empty, result?.Error ?? "Vault not found");
            }

            await _auditLogService.LogAsync("VAULT_INFO_RETRIEVED", 
                $"Retrieved info for vault {vaultId}", 
                "system");

            return new VaultInfoResult(
                true, 
                result.VaultId ?? vaultId, 
                result.Balance, 
                result.Currency ?? "EUR", 
                result.OwnerId ?? string.Empty, 
                null);
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "HTTP error getting vault info for {VaultId}", vaultId);
            return new VaultInfoResult(false, vaultId, 0, string.Empty, string.Empty, $"HTTP error: {ex.Message}");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting vault info for {VaultId}", vaultId);
            return new VaultInfoResult(false, vaultId, 0, string.Empty, string.Empty, ex.Message);
        }
    }

    private class VaultBalanceResponse
    {
        public bool Success { get; set; }
        public decimal Balance { get; set; }
        public string? Currency { get; set; }
        public string? Error { get; set; }
    }

    private class VaultUpdateResponse
    {
        public bool Success { get; set; }
        public string? Error { get; set; }
    }

    private class VaultInfoResponse
    {
        public bool Found { get; set; }
        public string? VaultId { get; set; }
        public decimal Balance { get; set; }
        public string? Currency { get; set; }
        public string? OwnerId { get; set; }
        public string? Error { get; set; }
    }
}
