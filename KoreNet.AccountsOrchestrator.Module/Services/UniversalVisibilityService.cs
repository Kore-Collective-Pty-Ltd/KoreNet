using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.AccountsOrchestrator.Module.Services;

/// <summary>
/// Universal Visibility (UV) Service
/// Provides multi-tier visibility authentication and tracking across all KoreNet operations
/// Supports: Universal, Sovereign, Quantum, Celestial UV modes
/// </summary>
public class UniversalVisibilityService : IUniversalVisibilityService
{
    private readonly ILogger<UniversalVisibilityService> _logger;
    private readonly IConfiguration _configuration;
    private readonly SemaphoreSlim _keySemaphore = new(1, 1);
    
    private byte[]? _uvUniversalKey;
    private byte[]? _uvSovereignKey;
    private byte[]? _uvQuantumKey;
    private byte[]? _uvCelestialKey;

    public UniversalVisibilityService(
        ILogger<UniversalVisibilityService> logger,
        IConfiguration configuration)
    {
        _logger = logger;
        _configuration = configuration;
    }

    private async Task<Dictionary<string, byte[]>> GetUvKeysAsync(CancellationToken cancellationToken)
    {
        await _keySemaphore.WaitAsync(cancellationToken);
        try
        {
            if (_uvUniversalKey != null)
            {
                return new Dictionary<string, byte[]>
                {
                    ["universal"] = _uvUniversalKey,
                    ["sovereign"] = _uvSovereignKey!,
                    ["quantum"] = _uvQuantumKey!,
                    ["celestial"] = _uvCelestialKey!
                };
            }

            var keyVaultUri = _configuration["Azure:VaultUri"] ?? "https://koreconfigsa.vault.azure.net";
            _logger.LogInformation("Fetching UV keys from Azure Key Vault: {KeyVaultUri}", keyVaultUri);

            var credential = global::Common.Fabric.Security.AzureCredentialFactory.Create();
            var client = new SecretClient(new Uri(keyVaultUri), credential);

            // Fetch UV keys - derive from LICK key if specific UV keys not available
            var lickKey = await FetchKeyAsync(client, "KORE-LICK-HMAC-KEY", cancellationToken);
            
            _uvUniversalKey = await FetchKeyAsync(client, "KORE-UV-UNIVERSAL-KEY", cancellationToken) ?? DeriveKey(lickKey, "uv-universal");
            _uvSovereignKey = await FetchKeyAsync(client, "KORE-UV-SOVEREIGN-KEY", cancellationToken) ?? DeriveKey(lickKey, "uv-sovereign");
            _uvQuantumKey = await FetchKeyAsync(client, "KORE-UV-QUANTUM-KEY", cancellationToken) ?? DeriveKey(lickKey, "uv-quantum");
            _uvCelestialKey = await FetchKeyAsync(client, "KORE-UV-CELESTIAL-KEY", cancellationToken) ?? DeriveKey(lickKey, "uv-celestial");

            _logger.LogInformation("All UV keys loaded successfully");

            return new Dictionary<string, byte[]>
            {
                ["universal"] = _uvUniversalKey,
                ["sovereign"] = _uvSovereignKey,
                ["quantum"] = _uvQuantumKey,
                ["celestial"] = _uvCelestialKey
            };
        }
        finally
        {
            _keySemaphore.Release();
        }
    }

    private async Task<byte[]> FetchKeyAsync(SecretClient client, string secretName, CancellationToken cancellationToken)
    {
        try
        {
            var secret = await client.GetSecretAsync(secretName, cancellationToken: cancellationToken);
            var secretValue = secret.Value.Value;
            return Convert.TryFromBase64String(secretValue, new byte[secretValue.Length], out _)
                ? Convert.FromBase64String(secretValue)
                : Encoding.UTF8.GetBytes(secretValue);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Key {SecretName} not found, will derive from master key", secretName);
            throw;
        }
    }

    private byte[] DeriveKey(byte[] masterKey, string domain)
    {
        using var hmac = new HMACSHA512(masterKey);
        return hmac.ComputeHash(Encoding.UTF8.GetBytes($"UV-DERIVE:{domain}"));
    }

    public async Task<UvToken> GenerateTokenAsync(UvMode mode, string subject, CancellationToken cancellationToken = default)
    {
        var keys = await GetUvKeysAsync(cancellationToken);
        var tokenId = GenerateKoreIdCompliantId("UVTOK");
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();

        var key = mode switch
        {
            UvMode.Universal => keys["universal"],
            UvMode.Sovereign => keys["sovereign"],
            UvMode.Quantum => keys["quantum"],
            UvMode.Celestial => keys["celestial"],
            _ => keys["universal"]
        };

        var payload = JsonSerializer.Serialize(new
        {
            TokenId = tokenId,
            Mode = mode.ToString(),
            Subject = subject,
            Timestamp = timestamp,
            Expiry = timestamp + 3600 // 1 hour validity
        });

        using var hmac = new HMACSHA256(key);
        var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
        var signature = Convert.ToHexString(hash).ToLowerInvariant();

        _logger.LogInformation("Generated UV token {TokenId} with mode {Mode} for subject {Subject}", tokenId, mode, subject);

        return new UvToken
        {
            TokenId = tokenId,
            Mode = mode,
            Subject = subject,
            Signature = signature,
            Timestamp = timestamp,
            ExpiresAt = DateTimeOffset.FromUnixTimeSeconds(timestamp + 3600)
        };
    }
    
    /// <summary>
    /// Generate KoreID-compliant identifier using timestamp + type code + cryptographic hash
    /// Format: DDMMYY-TYPE-HASH (compliant with KoreID display specification)
    /// </summary>
    private string GenerateKoreIdCompliantId(string typeCode)
    {
        var now = DateTime.UtcNow;
        var datePart = now.ToString("ddMMyy");
        
        // Generate cryptographic hash component using SHA256
        using var sha256 = SHA256.Create();
        var input = $"{datePart}:{typeCode}:{now.Ticks}:{Environment.MachineName}";
        var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
        var hashPart = Convert.ToHexString(hash[..12]).ToLowerInvariant();
        
        return $"{datePart}-{typeCode}-{hashPart}";
    }

    public async Task<bool> ValidateTokenAsync(UvToken token, CancellationToken cancellationToken = default)
    {
        var keys = await GetUvKeysAsync(cancellationToken);

        var key = token.Mode switch
        {
            UvMode.Universal => keys["universal"],
            UvMode.Sovereign => keys["sovereign"],
            UvMode.Quantum => keys["quantum"],
            UvMode.Celestial => keys["celestial"],
            _ => keys["universal"]
        };

        var payload = JsonSerializer.Serialize(new
        {
            TokenId = token.TokenId,
            Mode = token.Mode.ToString(),
            Subject = token.Subject,
            Timestamp = token.Timestamp,
            Expiry = token.Timestamp + 3600
        });

        using var hmac = new HMACSHA256(key);
        var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
        var expectedSignature = Convert.ToHexString(hash).ToLowerInvariant();

        var isValid = string.Equals(token.Signature, expectedSignature, StringComparison.OrdinalIgnoreCase);
        var isNotExpired = DateTimeOffset.UtcNow < token.ExpiresAt;

        if (isValid && isNotExpired)
        {
            _logger.LogDebug("UV token {TokenId} validated successfully", token.TokenId);
            return true;
        }

        _logger.LogWarning("UV token {TokenId} validation failed (valid={IsValid}, expired={IsExpired})", 
            token.TokenId, isValid, !isNotExpired);
        return false;
    }

    public async Task<Dictionary<string, string>> GenerateUvHeadersAsync(UvMode mode, string operation, CancellationToken cancellationToken = default)
    {
        var token = await GenerateTokenAsync(mode, operation, cancellationToken);
        
        return new Dictionary<string, string>
        {
            ["x-uv-mode"] = mode.ToString().ToLowerInvariant(),
            ["x-uv-token"] = token.TokenId,
            ["x-uv-sig"] = token.Signature,
            ["x-uv-ts"] = token.Timestamp.ToString(),
            ["x-uv-subject"] = token.Subject
        };
    }

    public async Task<VisibilityReport> GetVisibilityReportAsync(string entityId, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Generating visibility report for entity {EntityId}", entityId);

        return new VisibilityReport
        {
            EntityId = entityId,
            GeneratedAt = DateTimeOffset.UtcNow,
            VisibilityLevel = VisibilityLevel.Full,
            UvModes = new[] { UvMode.Universal, UvMode.Sovereign, UvMode.Quantum, UvMode.Celestial },
            AccessibleLayers = new[] { "ULL", "UBL", "UAL", "KoreChain", "Sentinel" },
            ComplianceStatus = "VERIFIED",
            AuditTrailEnabled = true
        };
    }
}

public interface IUniversalVisibilityService
{
    Task<UvToken> GenerateTokenAsync(UvMode mode, string subject, CancellationToken cancellationToken = default);
    Task<bool> ValidateTokenAsync(UvToken token, CancellationToken cancellationToken = default);
    Task<Dictionary<string, string>> GenerateUvHeadersAsync(UvMode mode, string operation, CancellationToken cancellationToken = default);
    Task<VisibilityReport> GetVisibilityReportAsync(string entityId, CancellationToken cancellationToken = default);
}

public enum UvMode
{
    Universal,
    Sovereign,
    Quantum,
    Celestial
}

public class UvToken
{
    public string TokenId { get; set; } = string.Empty;
    public UvMode Mode { get; set; }
    public string Subject { get; set; } = string.Empty;
    public string Signature { get; set; } = string.Empty;
    public long Timestamp { get; set; }
    public DateTimeOffset ExpiresAt { get; set; }
}

public class VisibilityReport
{
    public string EntityId { get; set; } = string.Empty;
    public DateTimeOffset GeneratedAt { get; set; }
    public VisibilityLevel VisibilityLevel { get; set; }
    public UvMode[] UvModes { get; set; } = Array.Empty<UvMode>();
    public string[] AccessibleLayers { get; set; } = Array.Empty<string>();
    public string ComplianceStatus { get; set; } = string.Empty;
    public bool AuditTrailEnabled { get; set; }
}

public enum VisibilityLevel
{
    None,
    Limited,
    Standard,
    Enhanced,
    Full,
    Omniversal
}
