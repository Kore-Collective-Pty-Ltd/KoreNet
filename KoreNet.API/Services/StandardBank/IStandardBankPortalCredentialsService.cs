namespace KoreNet.API.Services.StandardBank;

public interface IStandardBankPortalCredentialsService
{
    Task<StandardBankPortalCredentialStatus> GetStatusAsync(CancellationToken cancellationToken = default);

    Task<StandardBankPortalCredentialStoreResult> StoreAsync(
        StandardBankPortalCredentialsStoreRequest request,
        string? operatorEmail,
        CancellationToken cancellationToken = default);
}

public sealed class StandardBankPortalCredentialsStoreRequest
{
    public string ClientId { get; set; } = string.Empty;
    public string ClientSecret { get; set; } = string.Empty;
    public string? ApiKey { get; set; }
    public string? BaseUrl { get; set; }
    public string ConfirmationPhrase { get; set; } = string.Empty;
    public string? CorrelationId { get; set; }
}

public sealed class StandardBankPortalCredentialStatus
{
    public bool ClientIdConfigured { get; init; }
    public bool ClientSecretConfigured { get; init; }
    public bool ApiKeyConfigured { get; init; }
    public bool BaseUrlConfigured { get; init; }
    public bool FullyConfigured => ClientIdConfigured && ClientSecretConfigured && ApiKeyConfigured;
    public string KeyVaultName { get; init; } = "koreconfigsa";
    public string[] SecretNames { get; init; } =
        ["STANDARD-BANK-CLIENT-ID", "STANDARD-BANK-CLIENT-SECRET", "STANDARD-BANK-API-KEY", "STANDARD-BANK-API-BASE-URL"];
}

public sealed class StandardBankPortalCredentialStoreResult
{
    public bool Success { get; init; }
    public string CorrelationId { get; init; } = string.Empty;
    public string KeyVaultName { get; init; } = "koreconfigsa";
    public string[] StoredSecretNames { get; init; } = [];
    public string Message { get; init; } = string.Empty;
    public StandardBankPortalCredentialStatus Status { get; init; } = new();
}
