namespace KoreNet.API.Services.AbnAmro;

public interface IAbnAmroAccountInformationCredentialsService
{
    Task<AbnAmroAccountInformationCredentialStatus> GetStatusAsync(
        CancellationToken cancellationToken = default);

    Task<AbnAmroAccountInformationCredentialStoreResult> StoreAsync(
        AbnAmroAccountInformationCredentialStoreRequest request,
        string? operatorEmail,
        CancellationToken cancellationToken = default);
}

public sealed class AbnAmroAccountInformationCredentialStoreRequest
{
    public string ClientId { get; set; } = string.Empty;
    public string ApiKey { get; set; } = string.Empty;
    public string? BaseUrl { get; set; }
    public string? AuthUrl { get; set; }
    public string AccessMode { get; set; } = "direct";
    public string? Scope { get; set; }
    public string TransportCertificateBase64 { get; set; } = string.Empty;
    public string? TransportCertificatePassword { get; set; }
    public string? Rail { get; set; }
    public string ConfirmationPhrase { get; set; } = string.Empty;
    public string? CorrelationId { get; set; }
}

public sealed class AbnAmroAccountInformationRailCredentialStatus
{
    public string Rail { get; init; } = string.Empty;
    public bool ClientIdConfigured { get; init; }
    public bool ApiKeyConfigured { get; init; }
    public bool BaseUrlConfigured { get; init; }
    public bool AuthUrlConfigured { get; init; }
    public bool ScopeConfigured { get; init; }
    public bool ScopeValidForAccessMode { get; init; }
    public bool TransportCertificateConfigured { get; init; }
    public string AccessMode { get; init; } = "direct";
    public bool FullyConfigured =>
        ClientIdConfigured
        && ApiKeyConfigured
        && BaseUrlConfigured
        && AuthUrlConfigured
        && ScopeConfigured
        && ScopeValidForAccessMode
        && TransportCertificateConfigured;
    public string[] SecretNames { get; init; } = [];
}

public sealed class AbnAmroAccountInformationCredentialStatus
{
    public AbnAmroAccountInformationRailCredentialStatus Production { get; init; } = new();
    public AbnAmroAccountInformationRailCredentialStatus Sandbox { get; init; } = new();
    public bool AnyRailConfigured => Production.FullyConfigured || Sandbox.FullyConfigured;
    public string KeyVaultName { get; init; } = "koreconfigsa";
}

public sealed class AbnAmroAccountInformationCredentialStoreResult
{
    public bool Success { get; init; }
    public string CorrelationId { get; init; } = string.Empty;
    public string Rail { get; init; } = string.Empty;
    public string AccessMode { get; init; } = string.Empty;
    public string KeyVaultName { get; init; } = "koreconfigsa";
    public string[] StoredSecretNames { get; init; } = [];
    public string Message { get; init; } = string.Empty;
    public AbnAmroAccountInformationCredentialStatus Status { get; init; } = new();
}