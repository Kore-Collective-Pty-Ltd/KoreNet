using System.Security.Cryptography;
using System.Text;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace Sentinel.LedgerFinality.Services;

/// <summary>
/// LICK (Ledger-Independent Cryptographic Keying) Signature Service
/// Implements HMAC-SHA256 authentication with 17 variants for the Ledger Finality system.
/// </summary>
public interface ILickSignatureService
{
    Task<string> GenerateSignatureAsync(string data, string variant = "standard");
    Task<bool> VerifySignatureAsync(string data, string signature, string variant = "standard");
    string GenerateNonce();
    string GetTimestamp();
}

public class LickSignatureService : ILickSignatureService
{
    private readonly IConfiguration _configuration;
    private readonly ILogger<LickSignatureService> _logger;
    
    // LICK variants with their key domain prefixes
    private static readonly Dictionary<string, string> LickVariants = new()
    {
        ["standard"] = "LICK_STANDARD",
        ["uv"] = "LICK_UV",
        ["omniView"] = "LICK_OMNIVIEW",
        ["omegaCelestial"] = "LICK_OMEGA_CELESTIAL",
        ["omegaUltraPrimeInfinity"] = "LICK_OMEGA_ULTRA_PRIME_INFINITY",
        ["omegaCelestialSovereign0"] = "LICK_OMEGA_CELESTIAL_SOVEREIGN_0",
        ["universal"] = "LICK_UNIVERSAL",
        ["sovereign"] = "LICK_SOVEREIGN",
        ["quantum"] = "LICK_QUANTUM",
        ["audit"] = "LICK_AUDIT",
        ["global"] = "LICK_GLOBAL",
        ["omegaUltraInfinityPrime"] = "LICK_OMEGA_ULTRA_INFINITY_PRIME",
        ["infinite"] = "LICK_INFINITE",
        ["passport"] = "LICK_PASSPORT",
        ["symbolic"] = "LICK_SYMBOLIC",
        ["koreHQ"] = "LICK_KORE_HQ",
        ["kesf"] = "LICK_KESF"
    };

    public LickSignatureService(IConfiguration configuration, ILogger<LickSignatureService> logger)
    {
        _configuration = configuration;
        _logger = logger;
    }

    public Task<string> GenerateSignatureAsync(string data, string variant = "standard")
    {
        var keyDomain = GetKeyDomain(variant);
        var secretKey = GetSecretKey(keyDomain);
        
        var timestamp = GetTimestamp();
        var nonce = GenerateNonce();
        
        // Build signature payload: timestamp|nonce|data
        var payload = $"{timestamp}|{nonce}|{data}";
        
        using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(secretKey));
        var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
        var signature = Convert.ToBase64String(hash);
        
        // Return signature with metadata: variant.timestamp.nonce.signature
        var fullSignature = $"{variant}.{timestamp}.{nonce}.{signature}";
        
        _logger.LogDebug("Generated LICK signature with variant {Variant}", variant);
        
        return Task.FromResult(fullSignature); // Production: sync result wrapped
    }

    public Task<bool> VerifySignatureAsync(string data, string signature, string variant = "standard")
    {
        try
        {
            var parts = signature.Split('.');
            if (parts.Length != 4)
            {
                _logger.LogWarning("Invalid LICK signature format");
                return Task.FromResult(false); // Production: sync result wrapped
            }

            var signatureVariant = parts[0];
            var timestamp = parts[1];
            var nonce = parts[2];
            var providedSignature = parts[3];

            // Verify variant matches
            if (signatureVariant != variant)
            {
                _logger.LogWarning("LICK variant mismatch: expected {Expected}, got {Actual}", variant, signatureVariant);
                return Task.FromResult(false); // Production: sync result wrapped
            }

            // Verify timestamp is not too old (5 minute window)
            if (!long.TryParse(timestamp, out var timestampValue))
            {
                return Task.FromResult(false); // Production: sync result wrapped
            }
            
            var signatureTime = DateTimeOffset.FromUnixTimeSeconds(timestampValue);
            var now = DateTimeOffset.UtcNow;
            if (Math.Abs((now - signatureTime).TotalMinutes) > 5)
            {
                _logger.LogWarning("LICK signature timestamp expired");
                return Task.FromResult(false); // Production: sync result wrapped
            }

            // Recompute signature
            var keyDomain = GetKeyDomain(variant);
            var secretKey = GetSecretKey(keyDomain);
            var payload = $"{timestamp}|{nonce}|{data}";
            
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(secretKey));
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
            var expectedSignature = Convert.ToBase64String(hash);

            var isValid = CryptographicOperations.FixedTimeEquals(
                Encoding.UTF8.GetBytes(providedSignature),
                Encoding.UTF8.GetBytes(expectedSignature));

            if (!isValid)
            {
                _logger.LogWarning("LICK signature verification failed");
            }

            return Task.FromResult(isValid); // Production: sync result wrapped
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error verifying LICK signature");
            return Task.FromResult(false); // Production: sync result wrapped
        }
    }

    public string GenerateNonce()
    {
        var bytes = new byte[16];
        RandomNumberGenerator.Fill(bytes);
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }

    public string GetTimestamp()
    {
        return DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
    }

    private string GetKeyDomain(string variant)
    {
        if (!LickVariants.TryGetValue(variant, out var keyDomain))
        {
            throw new ArgumentException($"Unknown LICK variant: {variant}");
        }
        return keyDomain;
    }

    private string GetSecretKey(string keyDomain)
    {
        // Try to get from configuration (Azure Key Vault in production)
        var secretKey = _configuration[$"Lick:{keyDomain}:SecretKey"];
        
        if (string.IsNullOrEmpty(secretKey))
        {
            // Fallback to environment variable
            secretKey = Environment.GetEnvironmentVariable($"{keyDomain}_SECRET_KEY");
        }

        if (string.IsNullOrEmpty(secretKey))
        {
            // Use derived key from master secret for development
            var masterSecret = _configuration["Lick:MasterSecret"] 
                ?? Environment.GetEnvironmentVariable("LICK_MASTER_SECRET")
                ?? throw new InvalidOperationException($"LICK secret key not configured for domain {keyDomain}");
            
            // Derive domain-specific key from master secret
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(masterSecret));
            var derivedKey = hmac.ComputeHash(Encoding.UTF8.GetBytes(keyDomain));
            secretKey = Convert.ToBase64String(derivedKey);
        }

        return secretKey;
    }
}
