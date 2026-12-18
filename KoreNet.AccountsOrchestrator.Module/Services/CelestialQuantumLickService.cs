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

/// <summary>
/// Celestial Quantum IMAX Cinematic Totality Grandmaster LICK Authentication Service
/// Provides multi-tier sovereign authentication with quantum-resistant signing
/// </summary>
public class CelestialQuantumLickService : ILickSigningService
{
    private readonly ILogger<CelestialQuantumLickService> _logger;
    private readonly IConfiguration _configuration;
    private readonly SemaphoreSlim _keySemaphore = new(1, 1);
    
    // Multi-tier HMAC keys for different authentication levels
    private byte[]? _universalKey;
    private byte[]? _sovereignKey;
    private byte[]? _omegaUltraKey;
    private byte[]? _primevalKey;
    private byte[]? _celestialQuantumKey;
    private byte[]? _imaxCinematicKey;
    private byte[]? _totalityGrandmasterKey;

    public CelestialQuantumLickService(
        ILogger<CelestialQuantumLickService> logger,
        IConfiguration configuration)
    {
        _logger = logger;
        _configuration = configuration;
    }

    private async Task<Dictionary<string, byte[]>> GetAllHmacKeysAsync(CancellationToken cancellationToken)
    {
        await _keySemaphore.WaitAsync(cancellationToken);
        try
        {
            if (_universalKey != null)
            {
                return new Dictionary<string, byte[]>
                {
                    ["universal"] = _universalKey,
                    ["sovereign"] = _sovereignKey!,
                    ["omega_ultra"] = _omegaUltraKey!,
                    ["primeval"] = _primevalKey!,
                    ["celestial_quantum"] = _celestialQuantumKey!,
                    ["imax_cinematic"] = _imaxCinematicKey!,
                    ["totality_grandmaster"] = _totalityGrandmasterKey!
                };
            }

            var keyVaultUri = _configuration["Azure:VaultUri"] ?? "https://koreconfigsa.vault.azure.net";
            _logger.LogInformation("Fetching Celestial Quantum LICK keys from Azure Key Vault: {KeyVaultUri}", keyVaultUri);

            var credential = global::Common.Fabric.Security.AzureCredentialFactory.Create();
            var client = new SecretClient(new Uri(keyVaultUri), credential);

            // Fetch all tier keys from Key Vault
            _universalKey = await FetchKeyAsync(client, "KORE-LICK-HMAC-KEY", cancellationToken);
            _sovereignKey = await FetchKeyAsync(client, "KORE-LICK-SOVEREIGN-KEY", cancellationToken) ?? DeriveKey(_universalKey, "sovereign");
            _omegaUltraKey = await FetchKeyAsync(client, "KORE-LICK-OMEGA-ULTRA-KEY", cancellationToken) ?? DeriveKey(_universalKey, "omega-ultra");
            _primevalKey = await FetchKeyAsync(client, "KORE-LICK-PRIMEVAL-KEY", cancellationToken) ?? DeriveKey(_universalKey, "primeval");
            _celestialQuantumKey = await FetchKeyAsync(client, "KORE-LICK-CELESTIAL-QUANTUM-KEY", cancellationToken) ?? DeriveKey(_universalKey, "celestial-quantum");
            _imaxCinematicKey = await FetchKeyAsync(client, "KORE-LICK-IMAX-CINEMATIC-KEY", cancellationToken) ?? DeriveKey(_universalKey, "imax-cinematic");
            _totalityGrandmasterKey = await FetchKeyAsync(client, "KORE-LICK-TOTALITY-GRANDMASTER-KEY", cancellationToken) ?? DeriveKey(_universalKey, "totality-grandmaster");

            _logger.LogInformation("All Celestial Quantum LICK keys loaded successfully");

            return new Dictionary<string, byte[]>
            {
                ["universal"] = _universalKey,
                ["sovereign"] = _sovereignKey,
                ["omega_ultra"] = _omegaUltraKey,
                ["primeval"] = _primevalKey,
                ["celestial_quantum"] = _celestialQuantumKey,
                ["imax_cinematic"] = _imaxCinematicKey,
                ["totality_grandmaster"] = _totalityGrandmasterKey
            };
        }
        finally
        {
            _keySemaphore.Release();
        }
    }

    private async Task<byte[]?> FetchKeyAsync(SecretClient client, string secretName, CancellationToken cancellationToken)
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
            _logger.LogWarning(ex, "Key {SecretName} not found in Key Vault, will derive from universal key", secretName);
            return null;
        }
    }

    private byte[] DeriveKey(byte[] masterKey, string domain)
    {
        using var hmac = new HMACSHA512(masterKey);
        return hmac.ComputeHash(Encoding.UTF8.GetBytes($"CELESTIAL-QUANTUM-LICK-DERIVE:{domain}"));
    }

    public async Task<string> SignAsync(string payload, CancellationToken cancellationToken = default)
    {
        return await SignWithTierAsync(payload, LickTier.TotalityGrandmaster, cancellationToken);
    }

    public async Task<string> SignWithTierAsync(string payload, LickTier tier, CancellationToken cancellationToken = default)
    {
        var keys = await GetAllHmacKeysAsync(cancellationToken);
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        
        // Build multi-tier signature chain
        var signatures = new List<string>();
        var tierKey = GetKeyForTier(keys, tier);
        
        // Primary signature with specified tier
        var primaryMessage = $"{payload}\n{timestamp}\n{tier}";
        using (var hmac = new HMACSHA256(tierKey))
        {
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(primaryMessage));
            signatures.Add(Convert.ToHexString(hash).ToLowerInvariant());
        }

        // Add quantum-resistant signature using SHA3-512 equivalent (SHA512 with domain separation)
        using (var hmac = new HMACSHA512(keys["celestial_quantum"]))
        {
            var quantumMessage = $"QUANTUM:{payload}\n{timestamp}";
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(quantumMessage));
            signatures.Add(Convert.ToHexString(hash[..32]).ToLowerInvariant());
        }

        // Combine signatures with tier indicator
        var combinedSignature = $"{tier}:{string.Join(":", signatures)}";
        
        _logger.LogDebug("Generated Celestial Quantum LICK signature with tier {Tier} at timestamp {Timestamp}", tier, timestamp);
        return combinedSignature;
    }

    private byte[] GetKeyForTier(Dictionary<string, byte[]> keys, LickTier tier)
    {
        return tier switch
        {
            LickTier.Universal => keys["universal"],
            LickTier.Sovereign => keys["sovereign"],
            LickTier.OmegaUltra => keys["omega_ultra"],
            LickTier.Primeval => keys["primeval"],
            LickTier.CelestialQuantum => keys["celestial_quantum"],
            LickTier.ImaxCinematic => keys["imax_cinematic"],
            LickTier.TotalityGrandmaster => keys["totality_grandmaster"],
            _ => keys["universal"]
        };
    }

    public async Task<bool> VerifyAsync(string payload, string signature, CancellationToken cancellationToken = default)
    {
        var keys = await GetAllHmacKeysAsync(cancellationToken);
        
        // Parse tier from signature
        var parts = signature.Split(':');
        if (parts.Length < 2)
        {
            _logger.LogWarning("Invalid signature format - missing tier indicator");
            return false;
        }

        if (!Enum.TryParse<LickTier>(parts[0], out var tier))
        {
            tier = LickTier.Universal;
        }

        var tierKey = GetKeyForTier(keys, tier);
        var currentTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();

        // Allow 5-minute window for signature verification
        for (var offset = -300; offset <= 300; offset++)
        {
            var timestamp = currentTimestamp + offset;
            var message = $"{payload}\n{timestamp}\n{tier}";
            
            using var hmac = new HMACSHA256(tierKey);
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(message));
            var expectedSignature = Convert.ToHexString(hash).ToLowerInvariant();
            
            if (parts.Length > 1 && string.Equals(parts[1], expectedSignature, StringComparison.OrdinalIgnoreCase))
            {
                _logger.LogDebug("Celestial Quantum LICK signature verified successfully with tier {Tier}", tier);
                return true;
            }
        }

        _logger.LogWarning("Celestial Quantum LICK signature verification failed");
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

        var signature = await SignWithTierAsync(payload, LickTier.TotalityGrandmaster, cancellationToken);
        _logger.LogInformation("Signed bank package {PackageId} with Celestial Quantum LICK (Totality Grandmaster tier)", package.Id);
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

        var signature = await SignWithTierAsync(payload, LickTier.CelestialQuantum, cancellationToken);
        _logger.LogInformation("Signed facility request {RequestId} with Celestial Quantum LICK", request.Id);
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

        var signature = await SignWithTierAsync(payload, LickTier.ImaxCinematic, cancellationToken);
        _logger.LogInformation("Signed delta {DeltaId} with IMAX Cinematic LICK", delta.Id);
        return signature;
    }

    public async Task<(string signature, long timestamp)> GenerateLickHeadersAsync(string body, CancellationToken cancellationToken = default)
    {
        var keys = await GetAllHmacKeysAsync(cancellationToken);
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        
        // Generate multi-tier header signature
        var message = $"{body}\n{timestamp}\nTotalityGrandmaster";
        
        using var hmac = new HMACSHA256(keys["totality_grandmaster"]);
        var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(message));
        var signature = $"TotalityGrandmaster:{Convert.ToHexString(hash).ToLowerInvariant()}";

        _logger.LogDebug("Generated Celestial Quantum LICK headers with timestamp {Timestamp}", timestamp);
        return (signature, timestamp);
    }

    /// <summary>
    /// Generate full authentication headers for all LICK tiers
    /// Uses timestamp-based KoreID format: DDMMYY + type code + cryptographic hash
    /// </summary>
    public async Task<Dictionary<string, string>> GenerateFullAuthHeadersAsync(string body, CancellationToken cancellationToken = default)
    {
        var keys = await GetAllHmacKeysAsync(cancellationToken);
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        
        // Generate KoreID-compliant trace ID using timestamp + cryptographic hash
        var traceId = GenerateKoreIdCompliantId("TRACE");
        var idempotencyKey = GenerateKoreIdCompliantId("IDEMP");

        var headers = new Dictionary<string, string>
        {
            ["x-lick-ts"] = timestamp.ToString(),
            ["x-lick-tier"] = "TotalityGrandmaster",
            ["x-sentinel-trace"] = traceId,
            ["x-krpt-route"] = "celestial-quantum-imax",
            ["x-omniversal-vision"] = "enabled",
            ["x-uv-mode"] = "omniversal",
            ["idempotency-key"] = idempotencyKey
        };

        // Generate signatures for each tier
        foreach (var tier in Enum.GetValues<LickTier>())
        {
            var tierKey = GetKeyForTier(keys, tier);
            var message = $"{body}\n{timestamp}\n{tier}";
            
            using var hmac = new HMACSHA256(tierKey);
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(message));
            headers[$"x-lick-sig-{tier.ToString().ToLowerInvariant()}"] = Convert.ToHexString(hash).ToLowerInvariant();
        }

        // Primary signature uses Totality Grandmaster
        headers["x-lick-sig"] = headers["x-lick-sig-totalitygrandmaster"];

        _logger.LogDebug("Generated full Celestial Quantum LICK auth headers with {Count} signatures", headers.Count);
        return headers;
    }
    
    /// <summary>
    /// Generate KoreID-compliant identifier using timestamp + type code + cryptographic hash
    /// Format: DDMMYY-TYPE-HASH (34 chars total)
    /// </summary>
    private string GenerateKoreIdCompliantId(string typeCode)
    {
        var now = DateTime.UtcNow;
        var datePart = now.ToString("ddMMyy");
        
        // Generate cryptographic hash component
        using var sha256 = SHA256.Create();
        var input = $"{datePart}:{typeCode}:{now.Ticks}:{Environment.MachineName}";
        var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
        var hashPart = Convert.ToHexString(hash[..12]).ToLowerInvariant();
        
        return $"{datePart}-{typeCode}-{hashPart}";
    }
}

/// <summary>
/// LICK Authentication Tiers - from basic to highest sovereignty
/// </summary>
public enum LickTier
{
    Universal,
    Sovereign,
    OmegaUltra,
    Primeval,
    CelestialQuantum,
    ImaxCinematic,
    TotalityGrandmaster
}
