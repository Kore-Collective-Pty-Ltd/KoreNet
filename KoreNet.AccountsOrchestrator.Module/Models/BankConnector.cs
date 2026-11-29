namespace KoreNet.AccountsOrchestrator.Module.Models;

public class BankConnectorRegistry
{
    public ConnectorDefaults Defaults { get; set; } = new();
    public List<BankConnectorConfig> Banks { get; set; } = new();
}

public class ConnectorDefaults
{
    public bool IntrospectionRequired { get; set; } = true;
    public bool ManualOnlyIfIntrospectionFails { get; set; } = true;
    public ThrottleConfig Throttle { get; set; } = new();
}

public class ThrottleConfig
{
    public int MaxRps { get; set; } = 5;
    public int Burst { get; set; } = 10;
}

public class BankConnectorConfig
{
    public string BankName { get; set; } = string.Empty;
    public string ConnectorName { get; set; } = string.Empty;
    public string BIC { get; set; } = string.Empty;
    public string BaseUrlSecretRef { get; set; } = string.Empty;
    public AuthConfig Auth { get; set; } = new();
    public CapabilityProbeConfig CapabilityProbe { get; set; } = new();
    // Defaults intentionally NOT pre-populated: the configuration binder appends
    // configured entries after pre-populated defaults instead of replacing them,
    // which would shadow the configured fallback ordering. Consumers apply the
    // Portal/RMEmail default when this list is empty.
    public List<SubmissionChannel> SubmissionChannelFallback { get; set; } = new();
}

public class AuthConfig
{
    public string Mode { get; set; } = "oauth2";
    public string ClientIdSecretRef { get; set; } = string.Empty;
    public string ClientSecretSecretRef { get; set; } = string.Empty;
    public string TokenUrlSecretRef { get; set; } = string.Empty;
    public string ScopesSecretRef { get; set; } = string.Empty;
    public MtlsConfig? Mtls { get; set; }
}

public class MtlsConfig
{
    public bool Enabled { get; set; } = true;
    public string CertSecretRef { get; set; } = string.Empty;
    public string KeySecretRef { get; set; } = string.Empty;
}

public class CapabilityProbeConfig
{
    public string Whoami { get; set; } = "/whoami";
    public string Scopes { get; set; } = "/oauth/scopes";
    public string Endpoints { get; set; } = "/meta/endpoints";
    public string Accounts { get; set; } = "/accounts";
    public string Statements { get; set; } = "/statements";
    public string Beneficiaries { get; set; } = "/beneficiaries";
}

public class BankConnectorCredentials
{
    public string BankName { get; set; } = string.Empty;
    public string BaseUrl { get; set; } = string.Empty;
    public string ClientId { get; set; } = string.Empty;
    public string ClientSecret { get; set; } = string.Empty;
    public string TokenUrl { get; set; } = string.Empty;
    public string Scopes { get; set; } = string.Empty;
    public string? MtlsCertPem { get; set; }
    public string? MtlsKeyPem { get; set; }
    public string? AccessToken { get; set; }
    public DateTime? TokenExpiresAt { get; set; }
}
