using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Gating;

/// <summary>
/// Key Vault LICK Key Provider with fail-closed behavior.
/// CRITICAL: If Key Vault retrieval fails, execution MUST NOT proceed.
/// Local key fallback is FORBIDDEN for execution modes.
/// </summary>
public interface IKeyVaultLickKeyProvider
{
    bool ExecutionEnabled { get; }
    bool IsKeyAvailable { get; }
    Task<LickKeyResult> GetLickKeyAsync(bool forExecution = false);
    void ClearCache();
}

public class KeyVaultLickKeyProvider : IKeyVaultLickKeyProvider
{
    private readonly ILogger<KeyVaultLickKeyProvider> _logger;
    private readonly string _vaultUrl;
    private readonly string _secretName;
    private readonly bool _devAllowLocalKeys;
    private readonly bool _failClosed;
    
    private byte[]? _cachedKey;
    private string? _keyId;
    private bool _retrievalAttempted;
    private bool _retrievalSuccess;

    public KeyVaultLickKeyProvider(ILogger<KeyVaultLickKeyProvider> logger)
    {
        _logger = logger;
        _vaultUrl = Environment.GetEnvironmentVariable("AZURE_KEYVAULT_URL") ?? "https://koreconfigsa.vault.azure.net/";
        _secretName = Environment.GetEnvironmentVariable("LICK_SECRET_NAME") ?? "KORE-LICK-HMAC-KEY";
        _devAllowLocalKeys = bool.TryParse(Environment.GetEnvironmentVariable("DEV_ALLOW_LOCAL_KEYS"), out var dal) && dal;
        _failClosed = !bool.TryParse(Environment.GetEnvironmentVariable("FAIL_CLOSED_ON_KEYVAULT_ERROR"), out var fc) || fc;
        
        _logger.LogInformation(
            "KeyVaultLickKeyProvider initialized for {VaultUrl}, fail-closed: {FailClosed}, dev local keys: {DevAllowLocal}",
            _vaultUrl, _failClosed, _devAllowLocalKeys);
    }

    public bool ExecutionEnabled
    {
        get
        {
            if (_cachedKey != null) return true;
            if (_retrievalAttempted && !_retrievalSuccess) return !_failClosed;
            var result = GetLickKeyAsync(forExecution: true).GetAwaiter().GetResult();
            return result.Success;
        }
    }

    public bool IsKeyAvailable
    {
        get
        {
            if (_cachedKey != null) return true;
            var result = GetLickKeyAsync(forExecution: false).GetAwaiter().GetResult();
            return result.Success;
        }
    }

    public async Task<LickKeyResult> GetLickKeyAsync(bool forExecution = false)
    {
        // Return cached key if available
        if (_cachedKey != null)
        {
            return new LickKeyResult
            {
                Success = true,
                Key = _cachedKey,
                KeyId = _keyId
            };
        }
        
        // Try Azure Key Vault
        LickKeyResult keyResult;
        try
        {
            keyResult = await FetchFromKeyVaultAsync();
            if (keyResult.Success)
            {
                _cachedKey = keyResult.Key;
                _keyId = keyResult.KeyId;
                _retrievalSuccess = true;
                _logger.LogInformation("Successfully retrieved LICK key from Key Vault: {KeyId}", _keyId);
                return keyResult;
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Key Vault retrieval failed");
            keyResult = new LickKeyResult { Success = false, Error = ex.Message };
        }
        
        _retrievalAttempted = true;
        
        // CRITICAL: For execution mode, NEVER fall back to local keys
        if (forExecution)
        {
            if (_failClosed)
            {
                _logger.LogCritical(
                    "FAIL-CLOSED: Key Vault retrieval failed for execution mode. Execution is BLOCKED. Local fallback is FORBIDDEN.");
                return new LickKeyResult
                {
                    Success = false,
                    Error = "Key Vault retrieval failed. Execution blocked (fail-closed)."
                };
            }
            
            _logger.LogWarning(
                "Key Vault retrieval failed but fail-closed is disabled. THIS IS A SECURITY RISK.");
        }
        
        // For validation-only mode, check if dev local keys are allowed
        if (!forExecution && _devAllowLocalKeys)
        {
            _logger.LogWarning(
                "Using local LICK key for VALIDATION ONLY. This is only allowed in dev mode and NOT for execution.");
            var localKey = GetLocalKey();
            if (localKey != null)
            {
                return new LickKeyResult
                {
                    Success = true,
                    Key = localKey,
                    KeyId = "LOCAL-DEV-KEY"
                };
            }
        }
        
        return new LickKeyResult
        {
            Success = false,
            Error = keyResult.Error ?? "Key Vault retrieval failed and local fallback not allowed"
        };
    }

    private async Task<LickKeyResult> FetchFromKeyVaultAsync()
    {
        try
        {
            var clientId = Environment.GetEnvironmentVariable("AZURE_AD_CLIENT_ID") 
                ?? Environment.GetEnvironmentVariable("AZURE_CLIENT_ID");
            var clientSecret = Environment.GetEnvironmentVariable("AZURE_AD_CLIENT_SECRET") 
                ?? Environment.GetEnvironmentVariable("AZURE_CLIENT_SECRET");
            var tenantId = Environment.GetEnvironmentVariable("AZURE_AD_TENANT_ID") 
                ?? Environment.GetEnvironmentVariable("AZURE_TENANT_ID");
            var federatedTokenFile = Environment.GetEnvironmentVariable("AZURE_FEDERATED_TOKEN_FILE");

            Azure.Core.TokenCredential credential;
            if (!string.IsNullOrEmpty(federatedTokenFile)
                && !string.IsNullOrEmpty(clientId)
                && !string.IsNullOrEmpty(tenantId))
            {
                // Under AKS Workload Identity AZURE_CLIENT_ID is a managed identity, which Entra
                // rejects on the client-secret flow (AADSTS7000232) even if a secret is also present.
                credential = new WorkloadIdentityCredential(new WorkloadIdentityCredentialOptions
                {
                    TenantId = tenantId,
                    ClientId = clientId,
                    TokenFilePath = federatedTokenFile,
                });
                _logger.LogInformation("Using WorkloadIdentityCredential for Key Vault");
            }
            else if (!string.IsNullOrEmpty(clientId) && !string.IsNullOrEmpty(clientSecret) && !string.IsNullOrEmpty(tenantId))
            {
                credential = new ClientSecretCredential(tenantId, clientId, clientSecret);
                _logger.LogInformation("Using service principal credentials for Key Vault");
            }
            else
            {
                credential = global::Common.Fabric.Security.AzureCredentialFactory.Create();
                _logger.LogInformation("Using DefaultAzureCredential for Key Vault");
            }
            
            var client = new SecretClient(new Uri(_vaultUrl), credential);
            
            var secret = await client.GetSecretAsync(_secretName);
            
            // Decode the key (may be base64 encoded)
            byte[] keyBytes;
            try
            {
                keyBytes = Convert.FromBase64String(secret.Value.Value);
            }
            catch
            {
                keyBytes = System.Text.Encoding.UTF8.GetBytes(secret.Value.Value);
            }
            
            return new LickKeyResult
            {
                Success = true,
                Key = keyBytes,
                KeyId = $"{_vaultUrl}/{_secretName}/{secret.Value.Properties.Version}"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to fetch from Key Vault");
            throw;
        }
    }

    private byte[]? GetLocalKey()
    {
        var localKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY");
        if (string.IsNullOrEmpty(localKey)) return null;
        
        try
        {
            return Convert.FromBase64String(localKey);
        }
        catch
        {
            return System.Text.Encoding.UTF8.GetBytes(localKey);
        }
    }

    public void ClearCache()
    {
        _cachedKey = null;
        _keyId = null;
        _retrievalAttempted = false;
        _retrievalSuccess = false;
    }
}

public class LickKeyResult
{
    public bool Success { get; set; }
    public byte[]? Key { get; set; }
    public string? KeyId { get; set; }
    public string? Error { get; set; }
}
