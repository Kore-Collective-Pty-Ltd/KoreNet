namespace KoreNet.API.Services.AbnAmro;

public interface IAbnAmroPortalCredentialsService
{
    Task<AbnAmroPortalCredentialStatus> GetStatusAsync(CancellationToken cancellationToken = default);

    Task<AbnAmroPortalCredentialStoreResult> StoreAsync(
        AbnAmroPortalCredentialsStoreRequest request,
        string? operatorEmail,
        CancellationToken cancellationToken = default);
}

public sealed class AbnAmroPortalCredentialsStoreRequest
{
    public string ClientId { get; set; } = string.Empty;
    public string? ClientSecret { get; set; }
    public string? ApiKey { get; set; }
    public string? BaseUrl { get; set; }
    public string? AuthUrl { get; set; }
    public string? Scope { get; set; }
    public string TransportCertificateBase64 { get; set; } = string.Empty;
    public string? TransportCertificatePassword { get; set; }

    /// <summary>Target rail: "production" (default) or "sandbox". Rails are stored separately.</summary>
    public string? Rail { get; set; }

    public string ConfirmationPhrase { get; set; } = string.Empty;
    public string? CorrelationId { get; set; }
}

public sealed class AbnAmroPortalCredentialStatus
{
    public bool ClientIdConfigured { get; init; }
    public bool ClientSecretConfigured { get; init; }
    public bool ApiKeyConfigured { get; init; }
    public bool BaseUrlConfigured { get; init; }
    public bool AuthUrlConfigured { get; init; }
    public bool ScopeConfigured { get; init; }
    public bool TransportCertificateConfigured { get; init; }
    public bool FullyConfigured =>
        ClientIdConfigured && ApiKeyConfigured && AuthUrlConfigured
        && ScopeConfigured && TransportCertificateConfigured;

    public bool SandboxClientIdConfigured { get; init; }
    public bool SandboxClientSecretConfigured { get; init; }
    public bool SandboxApiKeyConfigured { get; init; }
    public bool SandboxBaseUrlConfigured { get; init; }
    public bool SandboxAuthUrlConfigured { get; init; }
    public bool SandboxScopeConfigured { get; init; }
    public bool SandboxTransportCertificateConfigured { get; init; }
    public bool SandboxFullyConfigured =>
        SandboxClientIdConfigured && SandboxApiKeyConfigured && SandboxAuthUrlConfigured
        && SandboxScopeConfigured && SandboxTransportCertificateConfigured;

    public bool BothRailsConfigured => FullyConfigured && SandboxFullyConfigured;

    public string KeyVaultName { get; init; } = "koreconfigsa";

    public string[] SecretNames { get; init; } =
        AbnAmroApiCredentialResolver.SecretNames(AbnAmroRail.Production);

    public string[] SandboxSecretNames { get; init; } =
        AbnAmroApiCredentialResolver.SecretNames(AbnAmroRail.Sandbox);
}

public sealed class AbnAmroPortalCredentialStoreResult
{
    public bool Success { get; init; }
    public string CorrelationId { get; init; } = string.Empty;
    public string Rail { get; init; } = "production";
    public string KeyVaultName { get; init; } = "koreconfigsa";
    public string[] StoredSecretNames { get; init; } = [];
    public string Message { get; init; } = string.Empty;
    public AbnAmroPortalCredentialStatus Status { get; init; } = new();
}
