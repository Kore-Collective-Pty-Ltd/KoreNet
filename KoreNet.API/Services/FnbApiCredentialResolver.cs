using System.Security.Cryptography.X509Certificates;

namespace KoreNet.API.Services;

/// <summary>
/// Resolves FNB Open Banking OAuth settings from sovereign-stack Key Vault aliases,
/// ASP.NET configuration, and standard operator env vars (fail-closed when missing).
/// </summary>
public static class FnbApiCredentialResolver
{
    private static readonly string[] ClientIdKeys =
    [
        "FnbApi:ClientId",
        "FnbApi__ClientId",
        "FNB_CLIENT_ID",
        "FNB-CLIENT-ID",
        "bank-fnb-client-id",
        "FNB-API-KEY",
    ];

    private static readonly string[] ClientSecretKeys =
    [
        "FnbApi:ClientSecret",
        "FnbApi__ClientSecret",
        "FNB_CLIENT_SECRET",
        "FNB-CLIENT-SECRET",
        "bank-fnb-client-secret",
        "FNB-API-SECRET",
    ];

    private static readonly string[] BaseUrlKeys =
    [
        "FnbApi:BaseUrl",
        "FnbApi__BaseUrl",
        "FNB_API_BASE",
        "FNB-API-BASE-URL",
        "bank-fnb-base-url",
    ];

    /// <summary>The gateway FNB issued in its KORE_COLLECTIVE.yaml, and the only one our
    /// credentials authenticate against. See PointsAtIssuedGateway for what is unresolved.</summary>
    public const string IssuedGatewayHost = "api.p.fnb.co.za";

    public const string IssuedGatewayBaseUrl = "https://" + IssuedGatewayHost + "/apigateway";

    private static readonly string[] EdgeBaseUrlKeys =
    [
        "FnbApi:EdgeBaseUrl",
        "FnbApi__EdgeBaseUrl",
        "FNB_EDGE_BASE_URL",
        "KORENET_FNB_EDGE_BASE_URL",
    ];

    // --- Mutual-TLS transport certificate (FNB-issued, base64 PKCS#12) ---

    private static readonly string[] TransportCertificateKeys =
    [
        "FnbApi:TransportCertificatePfxBase64",
        "FnbApi__TransportCertificatePfxBase64",
        "FNB_TRANSPORT_CERT_PFX_BASE64",
        "FNB-TRANSPORT-CERT-PFX",
        "bank-fnb-transport-cert-pfx",
    ];

    private static readonly string[] TransportCertificatePasswordKeys =
    [
        "FnbApi:TransportCertificatePassword",
        "FnbApi__TransportCertificatePassword",
        "FNB_TRANSPORT_CERT_PASSWORD",
        "FNB-TRANSPORT-CERT-PASSWORD",
        "bank-fnb-transport-cert-password",
    ];

    private static readonly string[] TrustedTopologyKeys =
    [
        "FnbApi:TrustedTopology",
        "FnbApi__TrustedTopology",
        "FNB_TRUSTED_TOPOLOGY",
    ];

    private static readonly string[] TrustedTopologyReferenceKeys =
    [
        "FnbApi:TrustedTopologyReference",
        "FnbApi__TrustedTopologyReference",
        "FNB_TRUSTED_TOPOLOGY_REFERENCE",
    ];

    private static readonly string[] ApNumberKeys =
    [
        "KoreNet:ApNumber",
        "KORENET_AP_NUMBER",
        "KORENET_ASN",
    ];

    public static string? ResolveClientId(IConfiguration configuration) =>
        FirstNonEmpty(ResolveFromConfiguration(configuration, ClientIdKeys));

    public static string? ResolveClientSecret(IConfiguration configuration) =>
        FirstNonEmpty(ResolveFromConfiguration(configuration, ClientSecretKeys));

    public static string ResolveBaseUrl(IConfiguration configuration)
    {
        if (RequiresSovereignStackPath(configuration))
        {
            return FirstNonEmpty(ResolveFromConfiguration(configuration, EdgeBaseUrlKeys))
                ?? "https://fnb.edge.korenet.cloud";
        }

        // The gateway FNB issued, and the only host our credentials authenticate against.
        // What is NOT established is whether its profile is payment-enabled. Measured to
        // 2026-09-18: reads work, and five instructions - three beneficiaries, ZAR 1 to
        // 8,750,000 - were each accepted with an instruction id then rejected AG01
        // TRANSACTION FORBIDDEN. That is equally consistent with a test gateway and with
        // an issued gateway whose payment entitlement was never provisioned, and only FNB
        // can say which.
        return FirstNonEmpty(ResolveFromConfiguration(configuration, BaseUrlKeys))
            ?? IssuedGatewayBaseUrl;
    }

    /// <summary>
    /// True when FNB calls leave via the issued gateway rather than a host an operator
    /// supplied. Detection only, and deliberately not a gate: this is the shipped default
    /// and reads through it work today, so refusing here would break working calls on an
    /// unresolved question.
    /// </summary>
    public static bool PointsAtIssuedGateway(IConfiguration configuration)
    {
        if (RequiresSovereignStackPath(configuration))
        {
            return false;
        }

        return Uri.TryCreate(ResolveBaseUrl(configuration), UriKind.Absolute, out var uri)
            && string.Equals(uri.Host, IssuedGatewayHost, StringComparison.OrdinalIgnoreCase);
    }

    /// <summary>
    /// Loads the FNB-issued client certificate used for mutual TLS. Returns null when none is
    /// provisioned. Observed behaviour without it: DNS resolves and the TLS handshake completes,
    /// then the gateway drops the session with no HTTP response, surfacing as a bare
    /// HttpRequestException rather than an auth error.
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
                "FNB transport certificate is not valid base64 PKCS#12 material.", ex);
        }

        var password = FirstNonEmpty(ResolveFromConfiguration(configuration, TransportCertificatePasswordKeys));
        try
        {
            return X509CertificateLoader.LoadPkcs12(pfxBytes, password);
        }
        catch (Exception ex)
        {
            throw new InvalidOperationException(
                "FNB transport certificate could not be loaded (bad password or corrupt PKCS#12).", ex);
        }
    }

    /// <summary>True when an FNB-issued transport certificate is provisioned.</summary>
    public static bool IsTransportCertificateConfigured(IConfiguration configuration) =>
        !string.IsNullOrWhiteSpace(
            FirstNonEmpty(ResolveFromConfiguration(configuration, TransportCertificateKeys)));

    public static string? ResolveApNumber(IConfiguration configuration) =>
        FirstNonEmpty(ResolveFromConfiguration(configuration, ApNumberKeys));

    public static string? ResolveTrustedTopologyReference(IConfiguration configuration) =>
        FirstNonEmpty(ResolveFromConfiguration(configuration, TrustedTopologyReferenceKeys));

    public static bool IsTrustedTopologyConfigured(IConfiguration configuration) =>
        Truthy(FirstNonEmpty(ResolveFromConfiguration(configuration, TrustedTopologyKeys)))
        && !string.IsNullOrWhiteSpace(ResolveApNumber(configuration));

    /// <summary>
    /// Fail-closed transport guard. The direct FNB gateway accepts either an FNB-issued client
    /// certificate or an origin that FNB has explicitly admitted by AP/ASN. OAuth remains required
    /// for both paths.
    /// </summary>
    public static void EnsureTransportSecurityConfigured(IConfiguration configuration)
    {
        if (RequiresSovereignStackPath(configuration)
            || IsTransportCertificateConfigured(configuration)
            || IsTrustedTopologyConfigured(configuration))
        {
            return;
        }

        throw new FnbTransportNotProvisionedException(
            "FNB transport authentication is not provisioned. Supply the FNB-issued "
            + "client certificate as base64 PKCS#12 in Key Vault alias FNB-TRANSPORT-CERT-PFX "
            + "(with FNB-TRANSPORT-CERT-PASSWORD), or set FnbApi:TrustedTopology=true together "
            + "with the KORENET_AP_NUMBER that FNB allowlisted. OAuth remains mandatory.");
    }

    /// <summary>
    /// True when FNB calls route to the KoreNet sovereign edge instead of FNB directly. An
    /// explicit per-bank setting wins over the fleet-wide flag; without that precedence
    /// FnbApi:UseSovereignStack=false cannot turn the edge path off while
    /// FOURONE7_REQUIRE_SOVEREIGN_STACK is set.
    /// </summary>
    public static bool RequiresSovereignStackPath(IConfiguration configuration)
    {
        var perBank = FirstNonEmpty(new[]
        {
            configuration["FnbApi:UseSovereignStack"],
            Environment.GetEnvironmentVariable("FnbApi__UseSovereignStack"),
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
            && !string.IsNullOrWhiteSpace(ResolveClientSecret(configuration)))
        {
            return;
        }

        throw new FnbTransportNotProvisionedException(
            "FNB OAuth credentials are not configured. Mount sovereign-stack secrets "
            + "(FNB-CLIENT-ID / FNB-CLIENT-SECRET or bank-fnb-client-id / bank-fnb-client-secret "
            + "from koreconfigsa or kv-edge-fnb) as FnbApi__ClientId and FnbApi__ClientSecret.");
    }

    private static IEnumerable<string?> ResolveFromConfiguration(
        IConfiguration configuration,
        IEnumerable<string> keys)
    {
        foreach (var key in keys)
        {
            yield return configuration[key];
            var envKey = key.Replace(':', '_');
            if (!envKey.Equals(key, StringComparison.Ordinal))
            {
                yield return Environment.GetEnvironmentVariable(envKey);
            }

            yield return Environment.GetEnvironmentVariable(key);
        }
    }

    private static string? FirstNonEmpty(IEnumerable<string?> values) =>
        values.FirstOrDefault(v => !string.IsNullOrWhiteSpace(v));

    private static bool Truthy(string? raw) =>
        !string.IsNullOrWhiteSpace(raw)
        && (raw.Equals("1", StringComparison.OrdinalIgnoreCase)
            || raw.Equals("true", StringComparison.OrdinalIgnoreCase)
            || raw.Equals("yes", StringComparison.OrdinalIgnoreCase)
            || raw.Equals("on", StringComparison.OrdinalIgnoreCase));
}
