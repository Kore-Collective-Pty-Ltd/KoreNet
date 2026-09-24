using System.Security.Cryptography;
using System.Text;

namespace KoreOrchestrator.Module.Services.Implementations;

/// <summary>
/// Shared helper for adding LICK HMAC signatures to HTTP requests.
/// Used by GovernanceIntegrationService and KoreNationIntegrationService.
/// </summary>
internal static class LickSignatureHelper
{
    internal static void AddLickSignature(HttpRequestMessage request, string json)
    {
        var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
        if (string.IsNullOrEmpty(lickKey))
            throw new InvalidOperationException(
                "[PRODUCTION-ENFORCEMENT] KORE_LICK_HMAC_KEY environment variable is required. " +
                "LICK HMAC signing cannot be skipped in production.");

        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
        var canonical = json + "\n" + timestamp;
        using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(lickKey));
        var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(canonical));
        var signature = BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
        request.Headers.Add("x-lick-ts", timestamp);
        request.Headers.Add("x-lick-sig", signature);
    }
}
