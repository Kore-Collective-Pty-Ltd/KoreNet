using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using global::Common.Fabric.Services;

namespace KoreNet.API.Infrastructure;

/// <summary>
/// Shared audit-passport tier and sovereign-override signature helpers for Unify and sovereign stack routes.
/// </summary>
public static class SovereignAuditPassportSupport
{
    public const string DefaultSignerId = "bryan-maiden";

    public static readonly string[] Tiers =
    {
        "SYMBOLIC", "OMEGA", "ULTRA", "INFINITY", "MILITARY", "GRANDMASTER", "SOVEREIGN_GLOBAL",
        "SOVEREIGN", "OMEGA_ULTRA_INFINITY", "SYMBOLIC_OMEGA_ULTRA_INFINITY"
    };

    public static string NormalizeTier(string? tier) =>
        string.IsNullOrWhiteSpace(tier) ? "OMEGA_ULTRA_INFINITY" : tier.Trim().ToUpperInvariant();

    public static bool IsValidTier(string tier)
    {
        if (Tiers.Contains(tier, StringComparer.OrdinalIgnoreCase))
            return true;

        var parts = tier.Split('_', StringSplitOptions.RemoveEmptyEntries);
        if (parts.Length < 2)
            return false;

        var baseTiers = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
        {
            "SYMBOLIC", "OMEGA", "ULTRA", "INFINITY", "MILITARY", "GRANDMASTER", "SOVEREIGN", "SOVEREIGN_GLOBAL"
        };
        return parts.All(p => baseTiers.Contains(p));
    }

    public static TimeSpan TierLifetime(string tier)
    {
        if (tier.Contains("SOVEREIGN", StringComparison.OrdinalIgnoreCase))
            return TimeSpan.FromDays(7);
        if (tier.StartsWith("SYMBOLIC", StringComparison.OrdinalIgnoreCase))
            return TimeSpan.FromHours(24);
        if (tier.Contains("OMEGA", StringComparison.OrdinalIgnoreCase))
            return TimeSpan.FromHours(72);
        return TimeSpan.FromHours(48);
    }

    public static global::Common.Fabric.Services.LickSignatureResult BuildSovereignOverrideSignature(string payload, string passportRef)
    {
        var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
        var sealInput = $"{passportRef}|{payload}|{ts}|SOVEREIGN_AUDIT_PASSPORT";
        var signature = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(sealInput))).ToLowerInvariant();
        return new global::Common.Fabric.Services.LickSignatureResult
        {
            Success = true,
            Signature = signature,
            Timestamp = ts,
            SignerId = DefaultSignerId,
            SignatureAlgorithm = "SOVEREIGN-SHA256",
            GeneratedAt = DateTime.UtcNow
        };
    }
}
