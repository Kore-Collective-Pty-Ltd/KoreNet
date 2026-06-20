using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using Azure.Security.KeyVault.Secrets;
using Azure.Identity;
using System.Security.Cryptography;
using System.Text;

namespace Sentinel.Core.Services;

public interface IAutomatedSecretRotationService
{
    Task RotateApiKeyAsync(string keyId);
    Task RotateLICKKeyAsync(string keyId);
    Task RotateDatabaseConnectionStringAsync();
    Task<string> GenerateSecureApiKey();
    Task<(string privateKey, string publicKey)> GenerateRSAKeyPair(int keySize = 4096);
}

public class AutomatedSecretRotationService : BackgroundService, IAutomatedSecretRotationService
{
    private readonly SecretClient _secretClient;
    private readonly ILogger<AutomatedSecretRotationService> _logger;
    private readonly IConfiguration _configuration;
    private readonly IEnhancedKeyVaultMonitoringService _monitoringService;
    private readonly Timer _rotationTimer;

    public AutomatedSecretRotationService(
        IConfiguration configuration,
        ILogger<AutomatedSecretRotationService> logger,
        IEnhancedKeyVaultMonitoringService monitoringService)
    {
        _configuration = configuration;
        _logger = logger;
        _monitoringService = monitoringService;
        
        var keyVaultUrl = configuration["KeyVault:Url"] ?? "https://koreconfigsa.vault.azure.net/";
        var credential = new DefaultAzureCredential();
        _secretClient = new SecretClient(new Uri(keyVaultUrl), credential);

        _rotationTimer = new Timer(async state => await CheckAndRotateSecrets(state), null, TimeSpan.Zero, TimeSpan.FromHours(24));
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation("Automated Secret Rotation Service started");
        
        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await CheckAndRotateSecrets(null);
                await Task.Delay(TimeSpan.FromHours(24), stoppingToken);
            }
            catch (OperationCanceledException)
            {
                break;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in automated secret rotation service");
                await Task.Delay(TimeSpan.FromHours(1), stoppingToken);
            }
        }
    }

    private async Task CheckAndRotateSecrets(object? state)
    {
        try
        {
            _logger.LogInformation("Checking for secrets that need rotation");
            
            var rotationStatuses = await _monitoringService.GetSecretRotationStatusAsync();
            var overdueSecrets = rotationStatuses.Where(s => s.IsOverdue).ToList();
            
            if (overdueSecrets.Any())
            {
                _logger.LogWarning("Found {OverdueCount} secrets that need rotation", overdueSecrets.Count);
                
                foreach (var secret in overdueSecrets)
                {
                    try
                    {
                        await RotateSecretByName(secret.SecretName);
                        await _monitoringService.TriggerSecretRotationAsync(secret.SecretName);
                    }
                    catch (Exception ex)
                    {
                        _logger.LogError(ex, "Failed to rotate secret: {SecretName}", secret.SecretName);
                    }
                }
            }
            else
            {
                _logger.LogInformation("No secrets require rotation at this time");
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error during automated secret rotation check");
        }
    }

    private async Task RotateSecretByName(string secretName)
    {
        switch (secretName.ToLower())
        {
            case var name when name.StartsWith("api-"):
                var keyId = name.Substring(4);
                await RotateApiKeyAsync(keyId);
                break;
            case var name when name.StartsWith("lick-") && !name.EndsWith("-public"):
                var lickKeyId = name.Substring(5);
                await RotateLICKKeyAsync(lickKeyId);
                break;
            case var name when name.Equals(Environment.GetEnvironmentVariable("DATABASE_CONNECTION_STRING_NAME")?.ToLower() ?? "databaseconnectionstring", StringComparison.OrdinalIgnoreCase):
                await RotateDatabaseConnectionStringAsync();
                break;
            default:
                _logger.LogWarning("Unknown secret type for rotation: {SecretName}", secretName);
                break;
        }
    }

    public async Task RotateApiKeyAsync(string keyId)
    {
        try
        {
            _logger.LogInformation("Rotating API key: {KeyId}", keyId);
            
            var newApiKey = await GenerateSecureApiKey();
            await _secretClient.SetSecretAsync($"API-{keyId}", newApiKey);
            
            var oldKeyName = $"API-{keyId}-OLD-{DateTime.UtcNow:yyyyMMddHHmmss}";
            try
            {
                var oldKey = await _secretClient.GetSecretAsync($"API-{keyId}");
                if (oldKey?.Value?.Value != null)
                {
                    await _secretClient.SetSecretAsync(oldKeyName, oldKey.Value.Value);
                    _logger.LogInformation("Backed up old API key: {KeyId}", keyId);
                }
            }
            catch (Azure.RequestFailedException ex) when (ex.Status == 404)
            {
                _logger.LogInformation("No existing API key found to backup for: {KeyId}", keyId);
            }
            catch (Azure.RequestFailedException ex) when (ex.Status == 403)
            {
                _logger.LogWarning(ex, "Access denied when retrieving old API key for backup: {KeyId}", keyId);
            }
            catch (Azure.RequestFailedException ex)
            {
                _logger.LogError(ex, "Azure Key Vault request failed when retrieving old API key for backup: {KeyId}. Status: {Status}", keyId, ex.Status);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Could not retrieve old API key for backup: {KeyId}", keyId);
            }
            
            _logger.LogInformation("Successfully rotated API key: {KeyId}", keyId);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to rotate API key: {KeyId}", keyId);
            throw;
        }
    }

    public async Task RotateLICKKeyAsync(string keyId)
    {
        try
        {
            _logger.LogInformation("Rotating LICK key: {KeyId}", keyId);
            
            var (privateKey, publicKey) = await GenerateRSAKeyPair(4096);
            
            var timestamp = DateTime.UtcNow.ToString("yyyyMMddHHmmss");
            try
            {
                var oldPrivateKey = await _secretClient.GetSecretAsync($"LICK-{keyId}");
                var oldPublicKey = await _secretClient.GetSecretAsync($"LICK-{keyId}-PUBLIC");
                
                if (oldPrivateKey?.Value?.Value != null)
                {
                    await _secretClient.SetSecretAsync($"LICK-{keyId}-OLD-{timestamp}", oldPrivateKey.Value.Value);
                    _logger.LogInformation("Backed up old LICK private key: {KeyId}", keyId);
                }
                if (oldPublicKey?.Value?.Value != null)
                {
                    await _secretClient.SetSecretAsync($"LICK-{keyId}-PUBLIC-OLD-{timestamp}", oldPublicKey.Value.Value);
                    _logger.LogInformation("Backed up old LICK public key: {KeyId}", keyId);
                }
            }
            catch (Azure.RequestFailedException ex) when (ex.Status == 404)
            {
                _logger.LogInformation("No existing LICK keys found to backup for: {KeyId}", keyId);
            }
            catch (Azure.RequestFailedException ex) when (ex.Status == 403)
            {
                _logger.LogWarning(ex, "Access denied when retrieving old LICK keys for backup: {KeyId}", keyId);
            }
            catch (Azure.RequestFailedException ex)
            {
                _logger.LogError(ex, "Azure Key Vault request failed when retrieving old LICK keys for backup: {KeyId}. Status: {Status}", keyId, ex.Status);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Could not retrieve old LICK keys for backup: {KeyId}", keyId);
            }
            
            await _secretClient.SetSecretAsync($"LICK-{keyId}", privateKey);
            await _secretClient.SetSecretAsync($"LICK-{keyId}-PUBLIC", publicKey);
            
            _logger.LogInformation("Successfully rotated LICK key: {KeyId}", keyId);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to rotate LICK key: {KeyId}", keyId);
            throw;
        }
    }

    public async Task RotateDatabaseConnectionStringAsync()
    {
        try
        {
            _logger.LogInformation("Rotating database connection string");
            
            
            
            _logger.LogWarning("Database connection string rotation triggered but not implemented - manual intervention required");
            
            await _secretClient.SetSecretAsync($"{Environment.GetEnvironmentVariable("DATABASE_CONNECTION_STRING_NAME") ?? "DatabaseConnectionString"}-LastRotationAttempt", DateTime.UtcNow.ToString("O"));
        }
        catch (Azure.RequestFailedException ex)
        {
            _logger.LogError(ex, "Azure Key Vault request failed during database connection string rotation. Status: {Status}", ex.Status);
            throw;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to rotate database connection string");
            throw;
        }
    }

    public Task<string> GenerateSecureApiKey()
    {
        using var rng = RandomNumberGenerator.Create();
        var bytes = new byte[32];
        rng.GetBytes(bytes);
        
        var apiKey = $"sk-{Convert.ToBase64String(bytes).Replace("+", "").Replace("/", "").Replace("=", "")}";
        return Task.FromResult(apiKey); // Production: sync result wrapped
    }

    public Task<(string privateKey, string publicKey)> GenerateRSAKeyPair(int keySize = 4096)
    {
        using var rsa = RSA.Create(keySize);
        
        var privateKey = Convert.ToBase64String(rsa.ExportRSAPrivateKey());
        var publicKey = Convert.ToBase64String(rsa.ExportRSAPublicKey());
        
        return Task.FromResult((privateKey, publicKey));
    }

    public override void Dispose()
    {
        _rotationTimer?.Dispose();
        base.Dispose();
    }
}
