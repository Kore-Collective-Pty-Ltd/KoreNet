using Microsoft.Extensions.Configuration;

namespace KoreNet.API.Services.AbnAmro;

/// <summary>ABN AMRO ISO 20022 rails. Sandbox and production are stored and resolved independently.</summary>
public enum AbnAmroRail
{
    Production,
    Sandbox,
}

/// <summary>
/// Resolves ABN AMRO ISO 20022 credentials per rail. Key Vault secret names use a per-rail
/// prefix so a sandbox upload can never overwrite the production set.
/// </summary>
public static class AbnAmroApiCredentialResolver
{
    public const string DefaultProductionBaseUrl = "https://api.abnamro.com";
    public const string DefaultSandboxBaseUrl = "https://api-sandbox.abnamro.com";
    public const string DefaultProductionAuthUrl = "https://auth-mtls.abnamro.com/as/token.oauth2";
    public const string DefaultSandboxAuthUrl = "https://auth-mtls-sandbox.abnamro.com/as/token.oauth2";
    public const string DefaultScope = "payment:unsigned:write payment:status:read";

    public static AbnAmroRail ParseRail(string? rail) =>
        string.Equals(rail?.Trim(), "sandbox", StringComparison.OrdinalIgnoreCase)
            ? AbnAmroRail.Sandbox
            : AbnAmroRail.Production;

    public static string RailName(AbnAmroRail rail) =>
        rail == AbnAmroRail.Sandbox ? "sandbox" : "production";

    /// <summary>Key Vault secret-name prefix. Production intentionally has no infix.</summary>
    public static string SecretPrefix(AbnAmroRail rail) =>
        rail == AbnAmroRail.Sandbox ? "ABN-AMRO-SANDBOX" : "ABN-AMRO";

    /// <summary>Configuration key prefix, matching the Key Vault configuration provider.</summary>
    public static string ConfigPrefix(AbnAmroRail rail) =>
        rail == AbnAmroRail.Sandbox ? "ABN-AMRO-SANDBOX" : "ABN-AMRO";

    public static string[] SecretNames(AbnAmroRail rail)
    {
        var p = SecretPrefix(rail);
        return
        [
            $"{p}-CLIENT-ID",
            $"{p}-CLIENT-SECRET",
            $"{p}-API-KEY",
            $"{p}-API-BASE-URL",
            $"{p}-AUTH-URL",
            $"{p}-SCOPE",
            $"{p}-TRANSPORT-CERTIFICATE",
            $"{p}-TRANSPORT-CERTIFICATE-PASSWORD",
        ];
    }

    public static string? ResolveClientId(IConfiguration configuration, AbnAmroRail rail) =>
        Resolve(configuration, rail, "CLIENT-ID", "ClientId");

    public static string? ResolveClientSecret(IConfiguration configuration, AbnAmroRail rail) =>
        Resolve(configuration, rail, "CLIENT-SECRET", "ClientSecret");

    public static string? ResolveApiKey(IConfiguration configuration, AbnAmroRail rail) =>
        Resolve(configuration, rail, "API-KEY", "ApiKey");

    public static string ResolveBaseUrl(IConfiguration configuration, AbnAmroRail rail)
    {
        var configured = Resolve(configuration, rail, "API-BASE-URL", "BaseUrl");
        if (!string.IsNullOrWhiteSpace(configured))
        {
            return configured.Trim();
        }

        return rail == AbnAmroRail.Sandbox ? DefaultSandboxBaseUrl : DefaultProductionBaseUrl;
    }

    public static string ResolveAuthUrl(IConfiguration configuration, AbnAmroRail rail)
    {
        var configured = Resolve(configuration, rail, "AUTH-URL", "AuthUrl");
        if (!string.IsNullOrWhiteSpace(configured))
        {
            return configured.Trim();
        }

        return rail == AbnAmroRail.Sandbox ? DefaultSandboxAuthUrl : DefaultProductionAuthUrl;
    }

    public static string ResolveScope(IConfiguration configuration, AbnAmroRail rail) =>
        Resolve(configuration, rail, "SCOPE", "Scope") ?? DefaultScope;

    public static string? ResolveTransportCertificate(IConfiguration configuration, AbnAmroRail rail) =>
        Resolve(configuration, rail, "TRANSPORT-CERTIFICATE", "TransportCertificate");

    public static string? ResolveTransportCertificatePassword(IConfiguration configuration, AbnAmroRail rail) =>
        Resolve(configuration, rail, "TRANSPORT-CERTIFICATE-PASSWORD", "TransportCertificatePassword");

    /// <summary>True when the rail has the Business Account Payment mTLS credentials.</summary>
    public static bool IsConfigured(IConfiguration configuration, AbnAmroRail rail) =>
        !string.IsNullOrWhiteSpace(ResolveClientId(configuration, rail))
        && !string.IsNullOrWhiteSpace(ResolveApiKey(configuration, rail))
        && !string.IsNullOrWhiteSpace(ResolveTransportCertificate(configuration, rail));

    /// <summary>Fail-closed guard used before any outbound ISO 20022 call.</summary>
    public static void EnsureConfigured(IConfiguration configuration, AbnAmroRail rail)
    {
        if (!IsConfigured(configuration, rail))
        {
            throw new InvalidOperationException(
                $"ABN AMRO {RailName(rail)} rail is not configured. Capture credentials via " +
                "POST /api/v1/abnamro/iso20022/credentials before dispatching.");
        }
    }

    private static string? Resolve(
        IConfiguration configuration,
        AbnAmroRail rail,
        string secretSuffix,
        string sectionKey)
    {
        var prefix = ConfigPrefix(rail);
        var candidates = new[]
        {
            $"{prefix}-{secretSuffix}",
            $"{prefix}_{secretSuffix.Replace('-', '_')}",
            $"AbnAmro:{RailName(rail)}:{sectionKey}",
            rail == AbnAmroRail.Production ? $"AbnAmro:{sectionKey}" : null,
        };

        foreach (var key in candidates)
        {
            if (string.IsNullOrEmpty(key))
            {
                continue;
            }

            var value = configuration[key];
            if (!string.IsNullOrWhiteSpace(value))
            {
                return value.Trim();
            }
        }

        var env = Environment.GetEnvironmentVariable(
            $"{prefix.Replace('-', '_')}_{secretSuffix.Replace('-', '_')}");
        return string.IsNullOrWhiteSpace(env) ? null : env.Trim();
    }
}
