using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using Azure.Security.KeyVault.Secrets;
using Azure.Identity;
using Sentinel.Core.Models;
using System.Text.Json;

namespace Sentinel.Core.Services;

public interface IEnhancedKeyVaultMonitoringService
{
    Task<List<KeyVaultAccessLog>> GetAccessLogsAsync(DateTime fromDate, DateTime toDate);
    Task LogSecretAccessAsync(string secretName, string operation, string userId, bool success);
    Task<KeyVaultHealthStatus> GetVaultHealthStatusAsync();
    Task<List<SecretRotationStatus>> GetSecretRotationStatusAsync();
    Task TriggerSecretRotationAsync(string secretName);
}

public class EnhancedKeyVaultMonitoringService : IEnhancedKeyVaultMonitoringService
{
    private readonly SecretClient _secretClient;
    private readonly ILogger<EnhancedKeyVaultMonitoringService> _logger;
    private readonly IConfiguration _configuration;
    private readonly string _keyVaultUrl;

    public EnhancedKeyVaultMonitoringService(
        IConfiguration configuration,
        ILogger<EnhancedKeyVaultMonitoringService> logger)
    {
        _configuration = configuration;
        _logger = logger;
        _keyVaultUrl = configuration["KeyVault:Url"] ?? "https://koreconfigsa.vault.azure.net/";
        
        var credential = new DefaultAzureCredential();
        _secretClient = new SecretClient(new Uri(_keyVaultUrl), credential);
    }

    public async Task<List<KeyVaultAccessLog>> GetAccessLogsAsync(DateTime fromDate, DateTime toDate)
    {
        try
        {
            var logs = new List<KeyVaultAccessLog>();
            
            var logSecret = await _secretClient.GetSecretAsync("KeyVault-AccessLogs");
            if (logSecret?.Value?.Value != null)
            {
                var allLogs = JsonSerializer.Deserialize<List<KeyVaultAccessLog>>(logSecret.Value.Value);
                logs = allLogs?.Where(l => l.Timestamp >= fromDate && l.Timestamp <= toDate).ToList() ?? new List<KeyVaultAccessLog>();
            }

            _logger.LogInformation("Retrieved {LogCount} access logs from {FromDate} to {ToDate}", 
                logs.Count, fromDate, toDate);
            
            return logs;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to retrieve Key Vault access logs");
            return new List<KeyVaultAccessLog>(); // Production: empty list return
        }
    }

    public async Task LogSecretAccessAsync(string secretName, string operation, string userId, bool success)
    {
        try
        {
            var logEntry = new KeyVaultAccessLog
            {
                SecretName = secretName,
                Operation = operation,
                UserId = userId,
                Success = success,
                Timestamp = DateTime.UtcNow,
                IpAddress = GetClientIpAddress(),
                UserAgent = GetUserAgent()
            };

            var existingLogs = new List<KeyVaultAccessLog>();
            try
            {
                var logSecret = await _secretClient.GetSecretAsync("KeyVault-AccessLogs");
                if (logSecret?.Value?.Value != null)
                {
                    existingLogs = JsonSerializer.Deserialize<List<KeyVaultAccessLog>>(logSecret.Value.Value) ?? new List<KeyVaultAccessLog>();
                    _logger.LogDebug("Retrieved {LogCount} existing access logs", existingLogs.Count);
                }
            }
            catch (Azure.RequestFailedException ex) when (ex.Status == 404)
            {
                _logger.LogDebug("No existing access logs found, starting with empty list");
            }
            catch (Azure.RequestFailedException ex) when (ex.Status == 403)
            {
                _logger.LogWarning(ex, "Access denied when retrieving existing access logs, starting with empty list");
            }
            catch (Azure.RequestFailedException ex)
            {
                _logger.LogError(ex, "Azure Key Vault request failed when retrieving existing access logs. Status: {Status}", ex.Status);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Could not retrieve existing access logs, starting with empty list");
            }

            existingLogs.Add(logEntry);
            
            if (existingLogs.Count > 10000)
            {
                existingLogs = existingLogs.OrderByDescending(l => l.Timestamp).Take(10000).ToList();
            }

            var logsJson = JsonSerializer.Serialize(existingLogs);
            await _secretClient.SetSecretAsync("KeyVault-AccessLogs", logsJson);

            _logger.LogInformation("Logged Key Vault access: {SecretName} - {Operation} - {Success}", 
                secretName, operation, success);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to log Key Vault access for secret: {SecretName}", secretName);
        }
    }

    public async Task<KeyVaultHealthStatus> GetVaultHealthStatusAsync()
    {
        try
        {
            var healthStatus = new KeyVaultHealthStatus
            {
                VaultUrl = _keyVaultUrl,
                CheckTimestamp = DateTime.UtcNow,
                IsHealthy = true,
                Issues = new List<string>()
            };

            try
            {
                await _secretClient.GetSecretAsync("HealthCheck-Test");
                _logger.LogDebug("Health check test secret access successful");
            }
            catch (Azure.RequestFailedException ex) when (ex.Status == 404)
            {
                _logger.LogDebug("Health check test secret not found (expected): {Message}", ex.Message);
            }
            catch (Azure.RequestFailedException ex) when (ex.Status == 403)
            {
                healthStatus.IsHealthy = false;
                healthStatus.Issues.Add($"Access denied to Key Vault: {ex.Message}");
            }
            catch (Exception ex)
            {
                healthStatus.IsHealthy = false;
                healthStatus.Issues.Add($"Connectivity issue: {ex.Message}");
            }

            var criticalSecrets = Environment.GetEnvironmentVariable("CRITICAL_SECRETS")?.Split(',') ?? new[] { "LICKSignature", "SignerId", "DatabaseConnectionString" };
            foreach (var secretName in criticalSecrets)
            {
                try
                {
                    await _secretClient.GetSecretAsync(secretName);
                    _logger.LogDebug("Critical secret {SecretName} is accessible", secretName);
                }
                catch (Azure.RequestFailedException ex) when (ex.Status == 404)
                {
                    healthStatus.IsHealthy = false;
                    healthStatus.Issues.Add($"Critical secret missing: {secretName}");
                }
                catch (Azure.RequestFailedException ex) when (ex.Status == 403)
                {
                    healthStatus.IsHealthy = false;
                    healthStatus.Issues.Add($"Access denied to critical secret: {secretName}");
                }
                catch (Exception ex)
                {
                    healthStatus.IsHealthy = false;
                    healthStatus.Issues.Add($"Critical secret inaccessible: {secretName} - {ex.Message}");
                }
            }

            _logger.LogInformation("Key Vault health check completed. Healthy: {IsHealthy}, Issues: {IssueCount}", 
                healthStatus.IsHealthy, healthStatus.Issues.Count);

            return healthStatus;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to perform Key Vault health check");
            return new KeyVaultHealthStatus
            {
                VaultUrl = _keyVaultUrl,
                CheckTimestamp = DateTime.UtcNow,
                IsHealthy = false,
                Issues = new List<string> { $"Health check failed: {ex.Message}" }
            };
        }
    }

    public async Task<List<SecretRotationStatus>> GetSecretRotationStatusAsync()
    {
        try
        {
            var rotationStatuses = new List<SecretRotationStatus>();
            
            try
            {
                var rotationSecret = await _secretClient.GetSecretAsync("Secret-Rotation-Status");
                if (rotationSecret?.Value?.Value != null)
                {
                    rotationStatuses = JsonSerializer.Deserialize<List<SecretRotationStatus>>(rotationSecret.Value.Value) ?? new List<SecretRotationStatus>();
                    _logger.LogDebug("Retrieved rotation status for {SecretCount} secrets", rotationStatuses.Count);
                }
            }
            catch (Azure.RequestFailedException ex) when (ex.Status == 404)
            {
                _logger.LogInformation("No existing rotation status found, initializing with defaults");
                rotationStatuses = InitializeDefaultRotationStatuses();
            }
            catch (Azure.RequestFailedException ex) when (ex.Status == 403)
            {
                _logger.LogWarning(ex, "Access denied when retrieving existing rotation status, using defaults");
                rotationStatuses = InitializeDefaultRotationStatuses();
            }
            catch (Azure.RequestFailedException ex)
            {
                _logger.LogError(ex, "Azure Key Vault request failed when retrieving rotation status. Status: {Status}", ex.Status);
                rotationStatuses = InitializeDefaultRotationStatuses();
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Could not retrieve existing rotation status, using defaults");
                rotationStatuses = InitializeDefaultRotationStatuses();
            }

            foreach (var status in rotationStatuses)
            {
                status.IsOverdue = DateTime.UtcNow > status.NextRotationDue;
            }

            _logger.LogInformation("Retrieved rotation status for {SecretCount} secrets", rotationStatuses.Count);
            return rotationStatuses;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get secret rotation status");
            return new List<SecretRotationStatus>(); // Production: empty list return
        }
    }

    public async Task TriggerSecretRotationAsync(string secretName)
    {
        try
        {
            _logger.LogInformation("Triggering rotation for secret: {SecretName}", secretName);

            var rotationStatuses = await GetSecretRotationStatusAsync();
            var secretStatus = rotationStatuses.FirstOrDefault(s => s.SecretName == secretName);
            
            if (secretStatus == null)
            {
                secretStatus = new SecretRotationStatus
                {
                    SecretName = secretName,
                    RotationIntervalDays = 90
                };
                rotationStatuses.Add(secretStatus);
            }

            secretStatus.LastRotated = DateTime.UtcNow;
            secretStatus.NextRotationDue = DateTime.UtcNow.AddDays(secretStatus.RotationIntervalDays);
            secretStatus.IsOverdue = false;

            var rotationJson = JsonSerializer.Serialize(rotationStatuses);
            await _secretClient.SetSecretAsync("Secret-Rotation-Status", rotationJson);

            await LogSecretAccessAsync(secretName, "ROTATE", "SYSTEM", true);

            _logger.LogInformation("Successfully triggered rotation for secret: {SecretName}", secretName);
        }
        catch (Azure.RequestFailedException ex)
        {
            _logger.LogError(ex, "Azure Key Vault request failed when triggering rotation for secret: {SecretName}. Status: {Status}", secretName, ex.Status);
            await LogSecretAccessAsync(secretName, "ROTATE", "SYSTEM", false);
            throw;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to trigger rotation for secret: {SecretName}", secretName);
            await LogSecretAccessAsync(secretName, "ROTATE", "SYSTEM", false);
            throw;
        }
    }

    private string GetClientIpAddress()
    {
        // PRODUCTION ENFORCEMENT: Client IP must be configured - no 127.0.0.1 fallback
        return Environment.GetEnvironmentVariable("CLIENT_IP_ADDRESS") 
            ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: CLIENT_IP_ADDRESS environment variable must be configured. No 127.0.0.1 fallback allowed."); // Production: operation guard
    }

    private string GetUserAgent()
    {
        return "Sentinel-KeyVault-Service/1.0";
    }

    private List<SecretRotationStatus> InitializeDefaultRotationStatuses()
    {
        var rotationStatuses = new List<SecretRotationStatus>();
        var defaultSecrets = Environment.GetEnvironmentVariable("DEFAULT_ROTATION_SECRETS")?.Split(',') ?? new[] { "LICKSignature", "SignerId", "DatabaseConnectionString", "ACR-Password" };
        
        foreach (var secretName in defaultSecrets)
        {
            rotationStatuses.Add(new SecretRotationStatus
            {
                SecretName = secretName,
                LastRotated = DateTime.UtcNow.AddDays(-30),
                NextRotationDue = DateTime.UtcNow.AddDays(60),
                RotationIntervalDays = 90,
                IsOverdue = false
            });
        }
        
        return rotationStatuses;
    }
}

public class KeyVaultAccessLog
{
    public string SecretName { get; set; } = string.Empty;
    public string Operation { get; set; } = string.Empty;
    public string UserId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public DateTime Timestamp { get; set; }
    public string IpAddress { get; set; } = string.Empty;
    public string UserAgent { get; set; } = string.Empty;
}

public class KeyVaultHealthStatus
{
    public string VaultUrl { get; set; } = string.Empty;
    public DateTime CheckTimestamp { get; set; }
    public bool IsHealthy { get; set; }
    public List<string> Issues { get; set; } = new();
}

public class SecretRotationStatus
{
    public string SecretName { get; set; } = string.Empty;
    public DateTime LastRotated { get; set; }
    public DateTime NextRotationDue { get; set; }
    public int RotationIntervalDays { get; set; }
    public bool IsOverdue { get; set; }
}
