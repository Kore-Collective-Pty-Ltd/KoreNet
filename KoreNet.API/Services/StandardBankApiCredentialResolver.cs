using System.Security.Cryptography.X509Certificates;

namespace KoreNet.API.Services;

/// <summary>
/// Standard Bank rail environment. Every rail is fail-closed: it requires the
/// Standard Bank tenant's credentials to be captured AND the rail to be armed
/// before it transmits.
/// </summary>
public enum StandardBankRail
{
    /// <summary>Live production rail (standardbank.bank.korenet.cloud).</summary>
    Production = 0,

    /// <summary>Sandbox / integration rail (sandbox.standardbank.bank.korenet.cloud).</summary>
    Sandbox = 1,

    /// <summary>Host-to-Host (ISO 20022 / SWIFT dispatch) rail on the tenant host.</summary>
    H2H = 2,
}

/// <summary>
/// Resolves Standard Bank Open Banking / H2H OAuth settings from Key Vault aliases,
/// ASP.NET configuration, and operator env vars (fail-closed when missing).
/// Rail-aware: the <see cref="StandardBankRail.Production"/> and
/// <see cref="StandardBankRail.Sandbox"/> rails resolve from independent
/// credential sets so each rail must have its own captured credentials.
/// </summary>
public static class StandardBankApiCredentialResolver
{
    private static readonly string[] ClientIdKeys =
    [
        "StandardBankApi:ClientId",
        "StandardBankApi__ClientId",
        "STANDARD_BANK_CLIENT_ID",
        "STANDARDBANK-CLIENT-ID",
        "bank-standardbank-client-id",
        "STANDARDBANK-API-KEY",
    ];

    private static readonly string[] ClientSecretKeys =
    [
        "StandardBankApi:ClientSecret",
        "StandardBankApi__ClientSecret",
        "STANDARD_BANK_CLIENT_SECRET",
        "STANDARDBANK-CLIENT-SECRET",
        "bank-standardbank-client-secret",
        "STANDARDBANK-API-SECRET",
    ];

    private static readonly string[] ApiKeyKeys =
    [
        "StandardBankApi:ApiKey",
        "StandardBankApi__ApiKey",
        "STANDARD_BANK_API_KEY",
        "STANDARDBANK-API-KEY",
    ];

    private static readonly string[] BaseUrlKeys =
    [
        "StandardBankApi:BaseUrl",
        "StandardBankApi__BaseUrl",
        "STANDARD_BANK_API_BASE",
        "STANDARDBANK-API-BASE-URL",
        "bank-standardbank-base-url",
    ];

    private static readonly string[] EdgeBaseUrlKeys =
    [
        "StandardBankApi:EdgeBaseUrl",
        "StandardBankApi__EdgeBaseUrl",
        "STANDARD_BANK_EDGE_BASE_URL",
        "KORENET_STANDARDBANK_EDGE_BASE_URL",
    ];

    private static readonly string[] AuthUrlKeys =
    [
        "StandardBankApi:AuthUrl",
        "StandardBankApi__AuthUrl",
        "STANDARD_BANK_AUTH_URL",
    ];

    // --- Mutual-TLS transport certificate (bank-issued QWAC/OBWAC, base64 PKCS#12) ---

    private static readonly string[] TransportCertificateKeys =
    [
        "StandardBankApi:TransportCertificatePfxBase64",
        "StandardBankApi__TransportCertificatePfxBase64",
        "STANDARD_BANK_TRANSPORT_CERT_PFX_BASE64",
        "STANDARDBANK-TRANSPORT-CERT-PFX",
        "bank-standardbank-transport-cert-pfx",
    ];

    private static readonly string[] TransportCertificatePasswordKeys =
    [
        "StandardBankApi:TransportCertificatePassword",
        "StandardBankApi__TransportCertificatePassword",
        "STANDARD_BANK_TRANSPORT_CERT_PASSWORD",
        "STANDARDBANK-TRANSPORT-CERT-PASSWORD",
        "bank-standardbank-transport-cert-password",
    ];

    // --- Trusted-topology transport (bank allowlists our network, no client cert issued) ---

    private static readonly string[] TrustedTopologyKeys =
    [
        "StandardBankApi:TrustedTopology",
        "StandardBankApi__TrustedTopology",
        "STANDARD_BANK_TRUSTED_TOPOLOGY",
        "STANDARD-BANK-TRUSTED-TOPOLOGY",
    ];

    private static readonly string[] TrustedTopologyReferenceKeys =
    [
        "StandardBankApi:TrustedTopologyReference",
        "StandardBankApi__TrustedTopologyReference",
        "STANDARD_BANK_TRUSTED_TOPOLOGY_REFERENCE",
        "STANDARD-BANK-TRUSTED-TOPOLOGY-REFERENCE",
    ];

    private static readonly string[] ApNumberKeys =
    [
        "KoreNet:ApNumber",
        "KORENET_AP_NUMBER",
        "KORENET_ASN",
        "KORENET-AP-NUMBER",
    ];

    // --- Cloudflare Access service token (bank-issued edge admission) ---
    // Standard Bank fronts the H2H IdP and API with Cloudflare Access; a service token is
    // required until/unless our egress ASN is admitted. Optional: absent means the request
    // goes without CF headers and the bank edge decides.

    private static readonly string[] CfAccessClientIdKeys =
    [
        "StandardBankApi:CfAccessClientId",
        "StandardBankApi__CfAccessClientId",
        "StandardBankApi:H2H:CfAccessClientId",
        "StandardBankApi__H2H__CfAccessClientId",
        "CF_ACCESS_CLIENT_ID",
        "CF-ACCESS-CLIENT-ID",
        "SBZAZAJJ_CF_ACCESS_CLIENT_ID",
        "STANDARD_BANK_CF_ACCESS_CLIENT_ID",
        "KORENET_BANK_CF_ACCESS_CLIENT_ID",
        "STANDARD-BANK-CF-ACCESS-CLIENT-ID",
        "bank-standardbank-cf-access-client-id",
    ];

    private static readonly string[] CfAccessClientSecretKeys =
    [
        "StandardBankApi:CfAccessClientSecret",
        "StandardBankApi__CfAccessClientSecret",
        "StandardBankApi:H2H:CfAccessClientSecret",
        "StandardBankApi__H2H__CfAccessClientSecret",
        "CF_ACCESS_CLIENT_SECRET",
        "CF-ACCESS-CLIENT-SECRET",
        "SBZAZAJJ_CF_ACCESS_CLIENT_SECRET",
        "STANDARD_BANK_CF_ACCESS_CLIENT_SECRET",
        "KORENET_BANK_CF_ACCESS_CLIENT_SECRET",
        "STANDARD-BANK-CF-ACCESS-CLIENT-SECRET",
        "bank-standardbank-cf-access-client-secret",
    ];

    // --- Sandbox rail credential sets (independent from production) ---

    private static readonly string[] SandboxClientIdKeys =
    [
        "StandardBankApi:Sandbox:ClientId",
        "StandardBankApi__Sandbox__ClientId",
        "STANDARD_BANK_SANDBOX_CLIENT_ID",
        "STANDARD-BANK-SANDBOX-CLIENT-ID",
        "STANDARDBANK-SANDBOX-CLIENT-ID",
        "bank-standardbank-sandbox-client-id",
    ];

    private static readonly string[] SandboxClientSecretKeys =
    [
        "StandardBankApi:Sandbox:ClientSecret",
        "StandardBankApi__Sandbox__ClientSecret",
        "STANDARD_BANK_SANDBOX_CLIENT_SECRET",
        "STANDARD-BANK-SANDBOX-CLIENT-SECRET",
        "STANDARDBANK-SANDBOX-CLIENT-SECRET",
        "bank-standardbank-sandbox-client-secret",
    ];

    private static readonly string[] SandboxApiKeyKeys =
    [
        "StandardBankApi:Sandbox:ApiKey",
        "StandardBankApi__Sandbox__ApiKey",
        "STANDARD_BANK_SANDBOX_API_KEY",
        "STANDARD-BANK-SANDBOX-API-KEY",
        "STANDARDBANK-SANDBOX-API-KEY",
    ];

    private static readonly string[] SandboxBaseUrlKeys =
    [
        "StandardBankApi:Sandbox:BaseUrl",
        "StandardBankApi__Sandbox__BaseUrl",
        "STANDARD_BANK_SANDBOX_API_BASE",
        "STANDARD-BANK-SANDBOX-API-BASE-URL",
        "STANDARDBANK-SANDBOX-API-BASE-URL",
        "bank-standardbank-sandbox-base-url",
    ];

    private const string SandboxEdgeDefault = "https://sandbox.standardbank.bank.korenet.cloud";

    // --- H2H rail credential sets (Host-to-Host ISO 20022 / SWIFT dispatch) ---

    private static readonly string[] H2HClientIdKeys =
    [
        "StandardBankApi:H2H:ClientId",
        "StandardBankApi__H2H__ClientId",
        "STANDARD_BANK_H2H_CLIENT_ID",
        "STANDARD-BANK-H2H-CLIENT-ID",
        "STANDARDBANK-H2H-CLIENT-ID",
        "bank-standardbank-h2h-client-id",
    ];

    private static readonly string[] H2HClientSecretKeys =
    [
        "StandardBankApi:H2H:ClientSecret",
        "StandardBankApi__H2H__ClientSecret",
        "STANDARD_BANK_H2H_CLIENT_SECRET",
        "STANDARD-BANK-H2H-CLIENT-SECRET",
        "STANDARDBANK-H2H-CLIENT-SECRET",
        "bank-standardbank-h2h-client-secret",
    ];

    private static readonly string[] H2HApiKeyKeys =
    [
        "StandardBankApi:H2H:ApiKey",
        "StandardBankApi__H2H__ApiKey",
        "STANDARD_BANK_H2H_API_KEY",
        "STANDARD-BANK-H2H-API-KEY",
        "STANDARDBANK-H2H-API-KEY",
    ];

    private static readonly string[] H2HBaseUrlKeys =
    [
        "StandardBankApi:H2H:BaseUrl",
        "StandardBankApi__H2H__BaseUrl",
        "STANDARD_BANK_H2H_API_BASE",
        "STANDARD-BANK-H2H-API-BASE-URL",
        "STANDARDBANK-H2H-API-BASE-URL",
        "bank-standardbank-h2h-base-url",
    ];

    private static readonly string[] H2HAuthUrlKeys =
    [
        "StandardBankApi:H2H:AuthUrl",
        "StandardBankApi__H2H__AuthUrl",
        "STANDARD_BANK_H2H_AUTH_URL",
        "STANDARD-BANK-H2H-AUTH-URL",
        "STANDARDBANK-H2H-AUTH-URL",
        "bank-standardbank-h2h-auth-url",
    ];

    /// <summary>Key Vault / config alias prefix for a rail's secret set.</summary>
    public static string AliasPrefix(StandardBankRail rail) => rail switch
    {
        StandardBankRail.Sandbox => "STANDARD-BANK-SANDBOX",
        StandardBankRail.H2H => "STANDARD-BANK-H2H",
        _ => "STANDARD-BANK",
    };

    public static string? ResolveClientId(IConfiguration configuration) =>
        FirstNonEmpty(ResolveFromConfiguration(configuration, ClientIdKeys));

    public static string? ResolveClientSecret(IConfiguration configuration) =>
        FirstNonEmpty(ResolveFromConfiguration(configuration, ClientSecretKeys));

    public static string? ResolveApiKey(IConfiguration configuration) =>
        FirstNonEmpty(ResolveFromConfiguration(configuration, ApiKeyKeys));

    // --- Rail-aware resolution ---

    public static string? ResolveClientId(IConfiguration configuration, StandardBankRail rail) => rail switch
    {
        StandardBankRail.Sandbox => FirstNonEmpty(ResolveFromConfiguration(configuration, SandboxClientIdKeys)),
        StandardBankRail.H2H => FirstNonEmpty(ResolveFromConfiguration(configuration, H2HClientIdKeys)),
        _ => ResolveClientId(configuration),
    };

    public static string? ResolveClientSecret(IConfiguration configuration, StandardBankRail rail) => rail switch
    {
        StandardBankRail.Sandbox => FirstNonEmpty(ResolveFromConfiguration(configuration, SandboxClientSecretKeys)),
        StandardBankRail.H2H => FirstNonEmpty(ResolveFromConfiguration(configuration, H2HClientSecretKeys)),
        _ => ResolveClientSecret(configuration),
    };

    public static string? ResolveApiKey(IConfiguration configuration, StandardBankRail rail) => rail switch
    {
        StandardBankRail.Sandbox => FirstNonEmpty(ResolveFromConfiguration(configuration, SandboxApiKeyKeys)),
        StandardBankRail.H2H => FirstNonEmpty(ResolveFromConfiguration(configuration, H2HApiKeyKeys)),
        _ => ResolveApiKey(configuration),
    };

    public static string ResolveBaseUrl(IConfiguration configuration, StandardBankRail rail) => rail switch
    {
        StandardBankRail.Sandbox => FirstNonEmpty(ResolveFromConfiguration(configuration, SandboxBaseUrlKeys)) ?? SandboxEdgeDefault,
        StandardBankRail.H2H => ResolveRequiredHttpsUrl(
            configuration,
            H2HBaseUrlKeys,
            "STANDARD-BANK-H2H-API-BASE-URL"),
        _ => ResolveBaseUrl(configuration),
    };

    public static string ResolveBaseUrl(IConfiguration configuration)
    {
        if (RequiresSovereignStackPath(configuration))
        {
            return FirstNonEmpty(ResolveFromConfiguration(configuration, EdgeBaseUrlKeys))
                ?? "https://standardbank.edge.korenet.cloud";
        }

        return ResolveRequiredHttpsUrl(
            configuration,
            BaseUrlKeys,
            "STANDARD-BANK-API-BASE-URL");
    }

    public static string ResolveAuthUrl(IConfiguration configuration) =>
        ResolveRequiredHttpsUrl(
            configuration,
            AuthUrlKeys,
            "STANDARD-BANK-AUTH-URL");

    public static string ResolveAuthUrl(IConfiguration configuration, StandardBankRail rail) =>
        rail == StandardBankRail.H2H
            ? ResolveRequiredHttpsUrl(
                configuration,
                H2HAuthUrlKeys,
                "STANDARD-BANK-H2H-AUTH-URL")
            : ResolveAuthUrl(configuration);

    /// <summary>
    /// Loads the bank-issued transport certificate (QWAC/OBWAC) used for mutual TLS to
    /// Standard Bank's gateway. Returns null when none is provisioned. KoreNet-internal
    /// certificates are NOT a substitute: Standard Bank's edge will reject any chain it
    /// did not issue, so a missing certificate must surface as a transport failure rather
    /// than a silent fallback to one-way TLS.
    /// </summary>
    public static X509Certificate2? ResolveTransportCertificate(IConfiguration configuration)
    {
        var pfxBase64 = FirstNonEmpty(ResolveFromConfiguration(configuration, TransportCertificateKeys));
        if (string.IsNullOrWhiteSpace(pfxBase64))
        {
            return null;
        }

        byte[] pfxBytes;
        try
        {
            pfxBytes = Convert.FromBase64String(pfxBase64.Trim());
        }
        catch (FormatException ex)
        {
            throw new InvalidOperationException(
                "Standard Bank transport certificate is not valid base64 PKCS#12 material.", ex);
        }

        var password = FirstNonEmpty(ResolveFromConfiguration(configuration, TransportCertificatePasswordKeys));
        try
        {
            return X509CertificateLoader.LoadPkcs12(pfxBytes, password);
        }
        catch (Exception ex)
        {
            throw new InvalidOperationException(
                "Standard Bank transport certificate could not be loaded (bad password or corrupt PKCS#12).", ex);
        }
    }

    /// <summary>True when a bank-issued transport certificate is provisioned.</summary>
    public static bool IsTransportCertificateConfigured(IConfiguration configuration) =>
        !string.IsNullOrWhiteSpace(
            FirstNonEmpty(ResolveFromConfiguration(configuration, TransportCertificateKeys)));

    /// <summary>
    /// The KoreNet AP number (ASN) Standard Bank allowlisted. AP number and ASN are the same
    /// identifier; callers must not mint a second value for one topology.
    /// </summary>
    public static string? ResolveApNumber(IConfiguration configuration) =>
        FirstNonEmpty(ResolveFromConfiguration(configuration, ApNumberKeys));

    /// <summary>The bank's own reference for the trust decision, recorded for audit.</summary>
    public static string? ResolveTrustedTopologyReference(IConfiguration configuration) =>
        FirstNonEmpty(ResolveFromConfiguration(configuration, TrustedTopologyReferenceKeys));

    public static string? ResolveCfAccessClientId(IConfiguration configuration) =>
        FirstNonEmpty(ResolveFromConfiguration(configuration, CfAccessClientIdKeys));

    public static string? ResolveCfAccessClientSecret(IConfiguration configuration) =>
        FirstNonEmpty(ResolveFromConfiguration(configuration, CfAccessClientSecretKeys));

    /// <summary>
    /// True when Standard Bank has admitted KoreNet's topology to its network and authenticates
    /// us by origin rather than by a client certificate. Requires the AP/ASN as well as the flag:
    /// the bank identifies us by that number, so a trust claim we cannot name is not usable.
    /// </summary>
    public static bool IsTrustedTopologyConfigured(IConfiguration configuration) =>
        Truthy(FirstNonEmpty(ResolveFromConfiguration(configuration, TrustedTopologyKeys)))
        && !string.IsNullOrWhiteSpace(ResolveApNumber(configuration));

    /// <summary>
    /// Fail-closed guard for transport authentication. Standard Bank's gateway admits us either
    /// by bank-issued client certificate or, once our topology is on their network, by allowlisted
    /// origin. The sovereign-edge path terminates inside KoreNet and is exempt. OAuth and the API
    /// key remain mandatory on every path — trusted topology replaces the certificate only.
    /// </summary>
    public static void EnsureTransportSecurityConfigured(
        IConfiguration configuration,
        StandardBankRail rail = StandardBankRail.Production)
    {
        if ((rail != StandardBankRail.H2H && RequiresSovereignStackPath(configuration))
            || IsTransportCertificateConfigured(configuration)
            || IsTrustedTopologyConfigured(configuration))
        {
            return;
        }

        throw new InvalidOperationException(
            "Standard Bank transport authentication is not provisioned. Either supply the "
            + "bank-issued QWAC/OBWAC as base64 PKCS#12 in Key Vault alias "
            + "STANDARDBANK-TRANSPORT-CERT-PFX (with STANDARDBANK-TRANSPORT-CERT-PASSWORD), or "
            + "— where Standard Bank has admitted the KoreNet topology to their network — set "
            + "StandardBankApi:TrustedTopology=true together with the allowlisted KORENET_AP_NUMBER "
            + "and the bank's StandardBankApi:TrustedTopologyReference. KoreNet-internal "
            + "certificates are not accepted by Standard Bank's gateway. OAuth remains mandatory "
            + "on both paths.");
    }

    /// <summary>
    /// True when Standard Bank calls route to the KoreNet sovereign edge instead of the bank
    /// directly. An explicit per-bank setting wins over the fleet-wide flag; without that
    /// precedence StandardBankApi:UseSovereignStack=false cannot turn the edge path off while
    /// FOURONE7_REQUIRE_SOVEREIGN_STACK is set.
    /// </summary>
    public static bool RequiresSovereignStackPath(IConfiguration configuration)
    {
        var perBank = FirstNonEmpty(new[]
        {
            configuration["StandardBankApi:UseSovereignStack"],
            Environment.GetEnvironmentVariable("StandardBankApi__UseSovereignStack"),
        });

        if (!string.IsNullOrWhiteSpace(perBank))
        {
            return Truthy(perBank);
        }

        return Truthy(configuration["FOURONE7_REQUIRE_SOVEREIGN_STACK"])
            || Truthy(Environment.GetEnvironmentVariable("FOURONE7_REQUIRE_SOVEREIGN_STACK"));
    }

    public static void EnsureOAuthConfigured(IConfiguration configuration)
    {
        if (!string.IsNullOrWhiteSpace(ResolveClientId(configuration))
            && !string.IsNullOrWhiteSpace(ResolveClientSecret(configuration))
            && !string.IsNullOrWhiteSpace(ResolveApiKey(configuration)))
        {
            return;
        }

        throw new InvalidOperationException(
            "Standard Bank OAuth credentials are not configured. Mount sovereign-stack secrets "
            + "(STANDARD_BANK_CLIENT_ID / STANDARD_BANK_CLIENT_SECRET / STANDARD_BANK_API_KEY "
            + "or bank-standardbank-* Key Vault aliases).");
    }

    /// <summary>
    /// Fail-closed guard for a specific rail. Each rail (sandbox and production)
    /// must have its own captured Standard Bank credentials before it operates.
    /// </summary>
    public static void EnsureOAuthConfigured(IConfiguration configuration, StandardBankRail rail)
    {
        if (!string.IsNullOrWhiteSpace(ResolveClientId(configuration, rail))
            && !string.IsNullOrWhiteSpace(ResolveClientSecret(configuration, rail))
            && !string.IsNullOrWhiteSpace(ResolveApiKey(configuration, rail)))
        {
            return;
        }

        var railName = rail.ToString().ToLowerInvariant();
        var prefix = AliasPrefix(rail);
        throw new InvalidOperationException(
            $"Standard Bank {railName} rail credentials are not captured. Capture them via "
            + $"POST /api/v1/standardbank/h2h/credentials (rail={railName}) with the confirmation "
            + $"phrase, or mount the corresponding Key Vault aliases in koreconfigsa "
            + $"({prefix}-CLIENT-ID / {prefix}-CLIENT-SECRET / {prefix}-API-KEY).");
    }

    private static string ResolveRequiredHttpsUrl(
        IConfiguration configuration,
        IEnumerable<string> keys,
        string canonicalAlias)
    {
        var value = FirstNonEmpty(ResolveFromConfiguration(configuration, keys));
        if (string.IsNullOrWhiteSpace(value))
        {
            throw new InvalidOperationException(
                $"Standard Bank endpoint {canonicalAlias} is not configured. "
                + "Use the bank-supplied endpoint; KoreNet does not guess bank hostnames.");
        }

        if (!Uri.TryCreate(value, UriKind.Absolute, out var uri)
            || uri.Scheme != Uri.UriSchemeHttps)
        {
            throw new InvalidOperationException(
                $"Standard Bank H2H endpoint {canonicalAlias} must be an absolute HTTPS URL.");
        }

        return uri.ToString();
    }

    /// <summary>True only when BOTH the production and sandbox rails have their credentials captured.</summary>
    public static bool BothRailsConfigured(IConfiguration configuration) =>
        IsRailConfigured(configuration, StandardBankRail.Production)
        && IsRailConfigured(configuration, StandardBankRail.Sandbox);

    /// <summary>True only when ALL THREE rails (production, sandbox, H2H) have their credentials captured.</summary>
    public static bool AllRailsConfigured(IConfiguration configuration) =>
        IsRailConfigured(configuration, StandardBankRail.Production)
        && IsRailConfigured(configuration, StandardBankRail.Sandbox)
        && IsRailConfigured(configuration, StandardBankRail.H2H);

    public static bool IsRailConfigured(IConfiguration configuration, StandardBankRail rail) =>
        !string.IsNullOrWhiteSpace(ResolveClientId(configuration, rail))
        && !string.IsNullOrWhiteSpace(ResolveClientSecret(configuration, rail))
        && !string.IsNullOrWhiteSpace(ResolveApiKey(configuration, rail));

    // --- Per-rail arm state ---
    // A rail transmits only when it is BOTH configured (credentials captured)
    // AND armed. Arm state persists as the Key Vault / config value
    // "<PREFIX>-ARMED" = "true"|"false". Sandbox defaults armed (non-production);
    // production and H2H default DISARMED (fail-closed) until explicitly armed.

    public static bool ResolveRailArmed(IConfiguration configuration, StandardBankRail rail)
    {
        var prefix = AliasPrefix(rail);
        var raw = FirstNonEmpty(ResolveFromConfiguration(configuration,
        [
            $"StandardBankApi:{rail}:Armed",
            $"StandardBankApi__{rail}__Armed",
            $"{prefix}-ARMED",
            $"{prefix.Replace('-', '_')}_ARMED",
        ]));

        if (raw is null)
        {
            // Fail-closed default: only sandbox is armed by default.
            return rail == StandardBankRail.Sandbox;
        }

        return Truthy(raw);
    }

    /// <summary>A rail is transmit-ready only when it is armed AND its credentials are captured.</summary>
    public static bool IsRailTransmitReady(IConfiguration configuration, StandardBankRail rail) =>
        ResolveRailArmed(configuration, rail) && IsRailConfigured(configuration, rail);

    /// <summary>
    /// Fail-closed guard used on the transmit path: throws unless the rail is
    /// both configured and armed.
    /// </summary>
    public static void EnsureRailTransmitReady(IConfiguration configuration, StandardBankRail rail)
    {
        EnsureOAuthConfigured(configuration, rail);
        if (!ResolveRailArmed(configuration, rail))
        {
            var railName = rail.ToString().ToLowerInvariant();
            throw new InvalidOperationException(
                $"Standard Bank {railName} rail is DISARMED. Arm it via "
                + $"POST /api/v1/standardbank/rails/{railName}/arm before it can transmit.");
        }
    }

    private static string? FirstNonEmpty(IEnumerable<string?> values)
    {
        foreach (var value in values)
        {
            if (!string.IsNullOrWhiteSpace(value))
            {
                return value.Trim();
            }
        }

        return null;
    }

    private static IEnumerable<string?> ResolveFromConfiguration(
        IConfiguration configuration,
        IEnumerable<string> keys)
    {
        foreach (var key in keys)
        {
            yield return configuration[key];
            yield return Environment.GetEnvironmentVariable(key.Replace(":", "__"));
            yield return Environment.GetEnvironmentVariable(key);
        }
    }

    private static bool Truthy(string? raw) =>
        raw is "1" or "true" or "TRUE" or "yes" or "on";
}
