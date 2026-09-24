using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System.Security.Cryptography;
using System.Text;

namespace KoreNet.WCF.Infrastructure;

public class LickAuthenticationService : ILickAuthenticationService
{
    private readonly ILogger<LickAuthenticationService> _logger;
    private readonly string _secretKey;
    
    public LickAuthenticationService(
        ILogger<LickAuthenticationService> logger,
        IConfiguration configuration)
    {
        _logger = logger;
        _secretKey = configuration["LICK:SecretKey"] 
            ?? throw new InvalidOperationException("LICK:SecretKey not configured"); // Production: operation guard
    }
    
    public async Task<bool> ValidateSignatureAsync(string signature, string timestamp, string payload)
    {
        try
        {
            var expectedSignature = await ComputeSignatureAsync(payload, timestamp);
            var isValid = signature.Equals(expectedSignature, StringComparison.OrdinalIgnoreCase);
            
            if (!isValid)
            {
                _logger.LogWarning("LICK signature validation failed");
            }
            
            return isValid;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating LICK signature");
            return false;
        }
    }
    
    public async Task<(string signature, string timestamp)> GenerateSignatureAsync(string payload)
    {
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
        var signature = await ComputeSignatureAsync(payload, timestamp);
        return (signature, timestamp);
    }
    
    public async Task<bool> ValidateWithTimestampCheckAsync(
        string signature, 
        string timestamp, 
        string payload, 
        int maxAgeSeconds = 300)
    {
        try
        {
            if (!long.TryParse(timestamp, out var timestampValue))
            {
                _logger.LogWarning("Invalid timestamp format: {Timestamp}", timestamp);
                return false;
            }
            
            var currentTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var age = currentTimestamp - timestampValue;
            
            if (age > maxAgeSeconds || age < -60) // Allow 60s clock skew
            {
                _logger.LogWarning("Timestamp too old or in future: {Age}s (max: {Max}s)", age, maxAgeSeconds);
                return false;
            }
            
            return await ValidateSignatureAsync(signature, timestamp, payload);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error in timestamp validation");
            return false;
        }
    }
    
    private async Task<string> ComputeSignatureAsync(string payload, string timestamp)
    {
        var message = $"{timestamp}:{payload}";
        var keyBytes = Encoding.UTF8.GetBytes(_secretKey);
        var messageBytes = Encoding.UTF8.GetBytes(message);
        
        using var hmac = new HMACSHA256(keyBytes);
        var hashBytes = await Task.Run(() => hmac.ComputeHash(messageBytes));
        return Convert.ToBase64String(hashBytes);
    }
}
