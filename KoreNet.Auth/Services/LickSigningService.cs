using System.Security.Cryptography;
using System.Text;
using KoreNet.Auth.Models;
using KoreNet.Config.Options;
using Microsoft.Extensions.Options;

namespace KoreNet.Auth.Services;

/// <summary>
/// LICK (Liquidity Infrastructure Cryptographic Keystore) signing service
/// for internal service-to-service authentication using HMAC-SHA256
/// </summary>
public class LickSigningService : ILickSigningService
{
    private readonly KoreNetOptions _options;
    private readonly Dictionary<string, byte[]> _keyCache = new();
    
    // Key domains for different service types
    private static readonly Dictionary<string, string> DefaultKeyDomains = new()
    {
        { "escrow", "escrow-signing-key" },
        { "settlement", "settlement-signing-key" },
        { "payment-gateway", "payment-gateway-signing-key" },
        { "vault", "vault-signing-key" },
        { "compliance", "compliance-signing-key" },
        { "audit", "audit-signing-key" },
        { "default", "default-signing-key" }
    };
    
    public LickSigningService(IOptions<KoreNetOptions> options)
    {
        _options = options.Value;
        InitializeKeys();
    }
    
    private void InitializeKeys()
    {
        // In production, keys would be loaded from Azure Key Vault
        // For now, generate deterministic keys based on domain names
        foreach (var domain in DefaultKeyDomains)
        {
            var keyMaterial = $"{_options.Security.JwtSecret}-{domain.Value}";
            _keyCache[domain.Key] = SHA256.HashData(Encoding.UTF8.GetBytes(keyMaterial));
        }
    }
    
    public Task<LickSignatureResult> SignAsync(LickSignatureRequest request, CancellationToken cancellationToken = default)
    {
        try
        {
            var timestamp = request.Timestamp ?? GenerateTimestamp();
            var key = GetKeyForDomain(request.KeyDomain);
            
            var dataToSign = $"{timestamp}:{request.Payload}";
            var signature = ComputeHmacSha256(key, dataToSign);
            
            return Task.FromResult(new LickSignatureResult
            {
                IsValid = true,
                Signature = signature,
                Timestamp = timestamp
            });
        }
        catch (Exception ex)
        {
            return Task.FromResult(new LickSignatureResult
            {
                IsValid = false,
                ErrorMessage = $"Signing failed: {ex.Message}"
            });
        }
    }
    
    public Task<bool> VerifyAsync(LickVerificationRequest request, CancellationToken cancellationToken = default)
    {
        try
        {
            // Check timestamp freshness (within 5 minutes)
            if (!IsTimestampValid(request.Timestamp))
            {
                return Task.FromResult(false);
            }
            
            var key = GetKeyForDomain(request.KeyDomain);
            var dataToSign = $"{request.Timestamp}:{request.Payload}";
            var expectedSignature = ComputeHmacSha256(key, dataToSign);
            
            return Task.FromResult(string.Equals(expectedSignature, request.Signature, StringComparison.OrdinalIgnoreCase));
        }
        catch
        {
            return Task.FromResult(false);
        }
    }
    
    public string GenerateTimestamp()
    {
        return DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
    }
    
    private byte[] GetKeyForDomain(string domain)
    {
        if (_keyCache.TryGetValue(domain.ToLowerInvariant(), out var key))
        {
            return key;
        }
        
        // Fall back to default key
        return _keyCache["default"];
    }
    
    private static string ComputeHmacSha256(byte[] key, string data)
    {
        using var hmac = new HMACSHA256(key);
        var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(data));
        return Convert.ToBase64String(hash);
    }
    
    private static bool IsTimestampValid(string timestamp)
    {
        if (!long.TryParse(timestamp, out var timestampMs))
        {
            return false;
        }
        
        var timestampTime = DateTimeOffset.FromUnixTimeMilliseconds(timestampMs);
        var now = DateTimeOffset.UtcNow;
        var diff = Math.Abs((now - timestampTime).TotalMinutes);
        
        return diff <= 5; // Valid within 5 minutes
    }
}
