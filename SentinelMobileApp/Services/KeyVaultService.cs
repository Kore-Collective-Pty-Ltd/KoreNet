using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using SentinelMobileApp.Models;
using System.Text.Json;

namespace SentinelMobileApp.Services;

public class KeyVaultService : IKeyVaultService
{
    private readonly SecretClient _secretClient;
    private readonly string _keyVaultUrl;
    private readonly HttpClient _httpClient;
    private readonly ILogger<KeyVaultService> _logger;
    private readonly JsonSerializerOptions _jsonOptions;

    public KeyVaultService(IConfiguration configuration, HttpClient httpClient, ILogger<KeyVaultService> logger)
    {
        _keyVaultUrl = configuration["KeyVault:Url"] ?? "https://koreconfigsa.vault.azure.net/";
        _httpClient = httpClient;
        _logger = logger;
        _jsonOptions = new JsonSerializerOptions { PropertyNameCaseInsensitive = true };
        
        var credential = new DefaultAzureCredential();
        _secretClient = new SecretClient(new Uri(_keyVaultUrl), credential);
    }

    public async Task<byte[]> GetSignatureAsync()
    {
        try
        {
            var secret = await _secretClient.GetSecretAsync(Environment.GetEnvironmentVariable("LICK_SIGNATURE_NAME") ?? "LICKSignature");
            return Convert.FromBase64String(secret.Value.Value);
        }
        catch (Exception ex)
        {
            throw new InvalidOperationException($"Failed to retrieve LICK signature: {ex.Message}");
        }
    }

    public async Task<Guid> GetSignerIdAsync()
    {
        try
        {
            var secret = await _secretClient.GetSecretAsync(Environment.GetEnvironmentVariable("SIGNER_ID_NAME") ?? "SignerId");
            return Guid.Parse(secret.Value.Value);
        }
        catch (Exception ex)
        {
            throw new InvalidOperationException($"Failed to retrieve signer ID: {ex.Message}");
        }
    }

    public async Task<string> GetSecretAsync(string secretName)
    {
        try
        {
            var secret = await _secretClient.GetSecretAsync(secretName);
            return secret.Value.Value;
        }
        catch (Exception ex)
        {
            throw new InvalidOperationException($"Failed to retrieve secret '{secretName}': {ex.Message}");
        }
    }

    public async Task StoreSecretAsync(string secretName, string secretValue)
    {
        try
        {
            await _secretClient.SetSecretAsync(secretName, secretValue);
        }
        catch (Exception ex)
        {
            throw new InvalidOperationException($"Failed to store secret '{secretName}': {ex.Message}");
        }
    }
    
    public async Task<List<ActivityLogEntry>> GetAuditLogsAsync(DateTime? startDate = null, DateTime? endDate = null, string? userId = null, string? component = null)
    {
        try
        {
            var queryParams = new List<string>();
            if (startDate.HasValue) queryParams.Add($"startDate={startDate.Value:yyyy-MM-ddTHH:mm:ssZ}");
            if (endDate.HasValue) queryParams.Add($"endDate={endDate.Value:yyyy-MM-ddTHH:mm:ssZ}");
            if (!string.IsNullOrEmpty(userId)) queryParams.Add($"userId={Uri.EscapeDataString(userId)}");
            if (!string.IsNullOrEmpty(component)) queryParams.Add($"component={Uri.EscapeDataString(component)}");
            
            var queryString = queryParams.Count > 0 ? "?" + string.Join("&", queryParams) : "";
            var response = await _httpClient.GetAsync($"/api/vault/audit-logs{queryString}");
            
            if (response.IsSuccessStatusCode)
            {
                var json = await response.Content.ReadAsStringAsync();
                return JsonSerializer.Deserialize<List<ActivityLogEntry>>(json, _jsonOptions) ?? new();
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting audit logs");
        }
        
        return new List<ActivityLogEntry>(); // Production: empty list return
    }

    public async Task<List<PaymentApproval>> GetPaymentApprovalsAsync()
    {
        try
        {
            var response = await _httpClient.GetAsync("/api/vault/payment-approvals");
            if (response.IsSuccessStatusCode)
            {
                var json = await response.Content.ReadAsStringAsync();
                return JsonSerializer.Deserialize<List<PaymentApproval>>(json, _jsonOptions) ?? new();
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting payment approvals");
        }
        
        return new List<PaymentApproval>(); // Production: empty list return
    }

    public async Task<bool> ValidateBuildKeyAsync(string buildKey)
    {
        await Task.CompletedTask; // Production: async operation completed
        // PRODUCTION: Build key validation requires real Azure Key Vault verification
        _logger.LogError("PRODUCTION: ValidateBuildKeyAsync requires real Azure Key Vault verification");
        throw new InvalidOperationException(
            "Build key validation requires real Azure Key Vault verification. " +
            "No simple length checks allowed in production.");
    }

    public async Task<string> GetBuildVariantAsync()
    {
        await Task.CompletedTask; // Production: async operation completed
        // PRODUCTION: Build variant retrieval requires real Azure Key Vault lookup
        _logger.LogError("PRODUCTION: GetBuildVariantAsync requires real Azure Key Vault lookup");
        throw new InvalidOperationException(
            "Build variant retrieval requires real Azure Key Vault lookup. " +
            "No compile-time preprocessor directives allowed in production.");
    }

    public async Task StoreBuildKeyAsync(string buildKey, string variant)
    {
        await Task.CompletedTask; // Production: async operation completed
        // PRODUCTION: Build key storage requires real Azure Key Vault integration
        _logger.LogError("PRODUCTION: StoreBuildKeyAsync requires real Azure Key Vault integration");
        throw new InvalidOperationException(
            "Build key storage requires real Azure Key Vault integration. " +
            "No no-op storage allowed in production.");
    }
}
