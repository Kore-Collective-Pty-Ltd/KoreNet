using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.AccountsOrchestrator.Module.Services;

public class LickSigningService : ILickSigningService
{
    private readonly ILogger<LickSigningService> _logger;
    private readonly IConfiguration _configuration;
    private byte[]? _hmacKey;
    private readonly SemaphoreSlim _keySemaphore = new(1, 1);

    public LickSigningService(
        ILogger<LickSigningService> logger,
        IConfiguration configuration)
    {
        _logger = logger;
        _configuration = configuration;
    }

    private async Task<byte[]> GetHmacKeyAsync(CancellationToken cancellationToken)
    {
        if (_hmacKey != null)
            return _hmacKey;

        await _keySemaphore.WaitAsync(cancellationToken);
        try
        {
            if (_hmacKey != null)
                return _hmacKey;

            var keyVaultUri = _configuration["Azure:VaultUri"] ?? "https://koreconfigsa.vault.azure.net";
            var secretName = _configuration["Lick:HmacKeySecretName"] ?? "KORE-LICK-HMAC-KEY";

            _logger.LogInformation("Fetching LICK HMAC key from Azure Key Vault: {KeyVaultUri}", keyVaultUri);

            var credential = global::Common.Fabric.Security.AzureCredentialFactory.Create();
            var client = new SecretClient(new Uri(keyVaultUri), credential);
            
            var secret = await client.GetSecretAsync(secretName, cancellationToken: cancellationToken);
            var secretValue = secret.Value.Value;

            _hmacKey = Convert.TryFromBase64String(secretValue, new byte[secretValue.Length], out _)
                ? Convert.FromBase64String(secretValue)
                : Encoding.UTF8.GetBytes(secretValue);

            _logger.LogInformation("LICK HMAC key loaded successfully");
            return _hmacKey;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to fetch LICK HMAC key from Azure Key Vault");
            throw;
        }
        finally
        {
            _keySemaphore.Release();
        }
    }

    public async Task<string> SignAsync(string payload, CancellationToken cancellationToken = default)
    {
        var key = await GetHmacKeyAsync(cancellationToken);
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var message = $"{payload}\n{timestamp}";
        
        using var hmac = new HMACSHA256(key);
        var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(message));
        var signature = Convert.ToHexString(hash).ToLowerInvariant();

        _logger.LogDebug("Generated LICK signature for payload with timestamp {Timestamp}", timestamp);
        return signature;
    }

    public async Task<bool> VerifyAsync(string payload, string signature, CancellationToken cancellationToken = default)
    {
        var key = await GetHmacKeyAsync(cancellationToken);
        
        var currentTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        for (var offset = -300; offset <= 300; offset++)
        {
            var timestamp = currentTimestamp + offset;
            var message = $"{payload}\n{timestamp}";
            
            using var hmac = new HMACSHA256(key);
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(message));
            var expectedSignature = Convert.ToHexString(hash).ToLowerInvariant();
            
            if (string.Equals(signature, expectedSignature, StringComparison.OrdinalIgnoreCase))
            {
                _logger.LogDebug("LICK signature verified successfully");
                return true;
            }
        }

        _logger.LogWarning("LICK signature verification failed");
        return false;
    }

    public async Task<string> SignBankPackageAsync(BankPackage package, CancellationToken cancellationToken = default)
    {
        var payload = JsonSerializer.Serialize(new
        {
            package.Id,
            package.BankName,
            package.GeneratedAt,
            PackageHash = package.PackageHash
        }, new JsonSerializerOptions { WriteIndented = false });

        var signature = await SignAsync(payload, cancellationToken);
        _logger.LogInformation("Signed bank package {PackageId} for bank {BankName}", package.Id, package.BankName);
        return signature;
    }

    public async Task<string> SignFacilityRequestAsync(CreditFacilityRequest request, CancellationToken cancellationToken = default)
    {
        var payload = JsonSerializer.Serialize(new
        {
            request.Id,
            request.FacilityType,
            request.RequestedLimit,
            request.Currency,
            request.RequestedAt
        }, new JsonSerializerOptions { WriteIndented = false });

        var signature = await SignAsync(payload, cancellationToken);
        _logger.LogInformation("Signed facility request {RequestId}", request.Id);
        return signature;
    }

    public async Task<string> SignDeltaAsync(Delta delta, CancellationToken cancellationToken = default)
    {
        var payload = JsonSerializer.Serialize(new
        {
            delta.Id,
            delta.Type,
            delta.Target,
            delta.CreatedAt
        }, new JsonSerializerOptions { WriteIndented = false });

        var signature = await SignAsync(payload, cancellationToken);
        _logger.LogInformation("Signed delta {DeltaId} of type {DeltaType}", delta.Id, delta.Type);
        return signature;
    }

    public async Task<(string signature, long timestamp)> GenerateLickHeadersAsync(string body, CancellationToken cancellationToken = default)
    {
        var key = await GetHmacKeyAsync(cancellationToken);
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var message = $"{body}\n{timestamp}";
        
        using var hmac = new HMACSHA256(key);
        var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(message));
        var signature = Convert.ToHexString(hash).ToLowerInvariant();

        _logger.LogDebug("Generated LICK headers with timestamp {Timestamp}", timestamp);
        return (signature, timestamp);
    }
}
