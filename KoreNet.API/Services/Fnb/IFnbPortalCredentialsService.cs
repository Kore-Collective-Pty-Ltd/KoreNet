namespace KoreNet.API.Services.Fnb;

public interface IFnbPortalCredentialsService
{
    Task<FnbPortalCredentialStatus> GetStatusAsync(CancellationToken cancellationToken = default);

    Task<FnbPortalCredentialStoreResult> StoreAsync(
        FnbPortalCredentialsStoreRequest request,
        string? operatorEmail,
        CancellationToken cancellationToken = default);
}

public sealed class FnbPortalCredentialsStoreRequest
{
    public string ClientId { get; set; } = string.Empty;
    public string ClientSecret { get; set; } = string.Empty;
    public string? BaseUrl { get; set; }
    public string ConfirmationPhrase { get; set; } = string.Empty;
    public string? CorrelationId { get; set; }
}

public sealed class FnbPortalCredentialStatus
{
    public bool ClientIdConfigured { get; init; }
    public bool ClientSecretConfigured { get; init; }
    public bool BaseUrlConfigured { get; init; }
    public bool FullyConfigured => ClientIdConfigured && ClientSecretConfigured;
    public string KeyVaultName { get; init; } = "koreconfigsa";
    public string[] SecretNames { get; init; } = ["FNB-CLIENT-ID", "FNB-CLIENT-SECRET", "FNB-API-BASE-URL"];
}

public sealed class FnbPortalCredentialStoreResult
{
    public bool Success { get; init; }
    public string CorrelationId { get; init; } = string.Empty;
    public string KeyVaultName { get; init; } = "koreconfigsa";
    public string[] StoredSecretNames { get; init; } = [];
    public string Message { get; init; } = string.Empty;
    public FnbPortalCredentialStatus Status { get; init; } = new();
}
