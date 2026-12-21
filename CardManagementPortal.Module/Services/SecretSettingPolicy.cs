using System.Text.RegularExpressions;

namespace CardManagementPortal.Module.Services;

public static partial class SecretSettingPolicy
{
    public static IReadOnlyList<string> AllowedAliases { get; } =
    [
        "kcm1-kcm2-url", "kcm1-trading1-url", "kcm1-trading2-url",
        "kcm2-afronexus-api-url", "kcm2-atomicswap-api-url", "kcm2-blockchain-api-url",
        "kcm2-commodityhub-api-url", "kcm2-compliance-api-url", "kcm2-corridor-api-url",
        "kcm2-escrow-api-url", "kcm2-fraud-api-url", "kcm2-governance-api-url",
        "kcm2-koreaudit-api-url", "kcm2-korebridge-api-url", "kcm2-korecard-api-url",
        "kcm2-korecardgateway-api-url", "kcm2-koredex-api-url", "kcm2-koreexchange-api-url",
        "kcm2-koreguard-api-url", "kcm2-korehq-api-url", "kcm2-koreid-api-url",
        "kcm2-koreiso20022-api-url", "kcm2-koreledger-api-url", "kcm2-korenation-api-url",
        "kcm2-korenet-api-url", "kcm2-korenow-api-url", "kcm2-koreoracle-api-url",
        "kcm2-koreorchestrator-api-url", "kcm2-korepay-api-url", "kcm2-korepulse-api-url",
        "kcm2-korerouter-api-url", "kcm2-koretreasury-api-url", "kcm2-korevault-api-url",
        "kcm2-lick-api-url", "kcm2-money-supply-api-url", "kcm2-onekore-api-url",
        "kcm2-oracle-api-url", "kcm2-paylockx-api-url", "kcm2-quantum-api-url",
        "kcm2-quest-api-url", "kcm2-saharasands-api-url", "kcm2-sentinel-api-url",
        "kcm2-settlement-api-url", "kcm2-smartcontracts-api-url", "kcm2-stablecoin-api-url",
        "kcm2-swiftbridge-api-url", "kcm2-tier-one-trading-api-url", "kcm2-treasury-api-url",
        "kcm2-ual-api-url", "kcm2-ull-api-url",
        "tier-one-market-data-url", "tier-one-data-sources-url",
        "trading2-koretradex-api-url",
    ];

    public static bool IsAllowedName(string name) => SecretNamePattern().IsMatch(name);

    public static string ValidateUrl(string value)
    {
        var normalized = value?.Trim() ?? string.Empty;
        if (normalized.Length is < 1 or > 2048
            || !Uri.TryCreate(normalized, UriKind.Absolute, out var uri)
            || !string.IsNullOrEmpty(uri.UserInfo)
            || !string.IsNullOrEmpty(uri.Fragment))
        {
            throw new ArgumentException("A valid absolute node URL is required.", nameof(value));
        }

        var koreNetHost = uri.Host.Equals("korenet.cloud", StringComparison.OrdinalIgnoreCase)
            || uri.Host.EndsWith(".korenet.cloud", StringComparison.OrdinalIgnoreCase);
        var secure = uri.Scheme.Equals(Uri.UriSchemeHttps, StringComparison.OrdinalIgnoreCase)
            && koreNetHost;
        var inCluster = uri.Scheme.Equals(Uri.UriSchemeHttp, StringComparison.OrdinalIgnoreCase)
            && uri.Host.EndsWith(".svc.cluster.local", StringComparison.OrdinalIgnoreCase);
        if (!secure && !inCluster)
        {
            throw new ArgumentException("Only KoreNet HTTPS or in-cluster service URLs are allowed.", nameof(value));
        }

        return uri.AbsoluteUri.TrimEnd('/');
    }

    public static string? NormalizeScope(string? scope)
    {
        if (string.IsNullOrWhiteSpace(scope))
        {
            return null;
        }

        var normalized = scope.Trim().ToUpperInvariant();
        return normalized is "KCM1" or "KCM2" or "TRADING1" or "TRADING2"
            ? normalized
            : throw new ArgumentException("Unknown secret scope.", nameof(scope));
    }

    public static string ResolveScope(string name) =>
        TryResolveScope(name, out var scope)
            ? scope
            : throw new ArgumentException("Secret alias is outside the supported scopes.", nameof(name));

    public static bool TryResolveScope(string name, out string scope)
    {
        if (name.StartsWith("kcm1-", StringComparison.OrdinalIgnoreCase))
        {
            scope = "KCM1";
            return true;
        }
        if (name.StartsWith("kcm2-", StringComparison.OrdinalIgnoreCase))
        {
            scope = "KCM2";
            return true;
        }
        if (name.StartsWith("tier-one-", StringComparison.OrdinalIgnoreCase))
        {
            scope = "TRADING1";
            return true;
        }
        if (name.StartsWith("trading2-", StringComparison.OrdinalIgnoreCase))
        {
            scope = "TRADING2";
            return true;
        }

        scope = string.Empty;
        return false;
    }

    [GeneratedRegex("^(kcm1|kcm2|tier-one|trading2)-[a-z0-9][a-z0-9-]{0,119}[a-z0-9]$")]
    private static partial Regex SecretNamePattern();
}