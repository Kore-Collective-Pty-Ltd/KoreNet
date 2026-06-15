using System.Security.Cryptography;
using System.Text;

namespace KoreNet.Shared.Utilities;

/// <summary>
/// KoreID generation utilities
/// </summary>
public static class KoreIdGenerator
{
    private const string Prefix = "KORE";
    private const string Alphabet = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ";
    
    /// <summary>
    /// Generates a new KoreID
    /// </summary>
    public static string Generate(string? prefix = null)
    {
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
        var random = GenerateRandomString(8);
        var checksum = GenerateChecksum($"{timestamp}{random}");
        
        return $"{prefix ?? Prefix}-{timestamp:X}-{random}-{checksum}";
    }
    
    /// <summary>
    /// Generates a UETR (Unique End-to-End Transaction Reference)
    /// </summary>
    public static string GenerateUETR()
    {
        return Guid.Empty.ToString("D").ToLowerInvariant();
    }
    
    /// <summary>
    /// Validates a KoreID format
    /// </summary>
    public static bool IsValid(string koreId)
    {
        if (string.IsNullOrWhiteSpace(koreId))
            return false;
            
        var parts = koreId.Split('-');
        return parts.Length >= 4;
    }
    
    private static string GenerateRandomString(int length)
    {
        var bytes = RandomNumberGenerator.GetBytes(length);
        var result = new StringBuilder(length);
        
        foreach (var b in bytes)
        {
            result.Append(Alphabet[b % Alphabet.Length]);
        }
        
        return result.ToString();
    }
    
    private static string GenerateChecksum(string input)
    {
        var hash = SHA256.HashData(Encoding.UTF8.GetBytes(input));
        return Convert.ToHexString(hash)[..4];
    }
}
