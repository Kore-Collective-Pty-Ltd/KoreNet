using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using global::Common.Fabric.Audit;
using KoreNet.API.Services;

namespace KoreNet.API.Services.Fnb;

public sealed class FnbPortalCredentialsService : IFnbPortalCredentialsService
{
    public const string ConfirmationPhraseRequired = "CONFIRM FNB PORTAL CREDENTIALS";

    private readonly IConfiguration _configuration;
    private readonly ILogger<FnbPortalCredentialsService> _logger;
    private readonly IAuditTrail _auditTrail;

    public FnbPortalCredentialsService(
        IConfiguration configuration,
        ILogger<FnbPortalCredentialsService> logger,
        IAuditTrail auditTrail)
    {
        _configuration = configuration;
        _logger = logger;
        _auditTrail = auditTrail;
    }

    public Task<FnbPortalCredentialStatus> GetStatusAsync(CancellationToken cancellationToken = default)
    {
        var status = new FnbPortalCredentialStatus
        {
            ClientIdConfigured = !string.IsNullOrWhiteSpace(FnbApiCredentialResolver.ResolveClientId(_configuration)),
            ClientSecretConfigured = !string.IsNullOrWhiteSpace(FnbApiCredentialResolver.ResolveClientSecret(_configuration)),
            BaseUrlConfigured = HasBaseUrlConfigured(),
            KeyVaultName = ResolveKeyVaultName(),
        };
        return Task.FromResult(status);
    }

    public async Task<FnbPortalCredentialStoreResult> StoreAsync(
        FnbPortalCredentialsStoreRequest request,
        string? operatorEmail,
        CancellationToken cancellationToken = default)
    {
        var correlationId = string.IsNullOrWhiteSpace(request.CorrelationId)
            ? $"FNB-CRED-{Guid.NewGuid():N}"[..24]
            : request.CorrelationId.Trim();

        if (!string.Equals(
                request.ConfirmationPhrase?.Trim(),
                ConfirmationPhraseRequired,
                StringComparison.Ordinal))
        {
            return new FnbPortalCredentialStoreResult
            {
                Success = false,
                CorrelationId = correlationId,
                Message = $"Confirmation phrase must be exactly: {ConfirmationPhraseRequired}",
            };
        }

        if (string.IsNullOrWhiteSpace(request.ClientId) || string.IsNullOrWhiteSpace(request.ClientSecret))
        {
            return new FnbPortalCredentialStoreResult
            {
                Success = false,
                CorrelationId = correlationId,
                Message = "clientId and clientSecret are required.",
            };
        }

        var vaultName = ResolveKeyVaultName();
        var vaultUrl = _configuration["Azure:KeyVault:Url"]
            ?? $"https://{vaultName}.vault.azure.net";

        var stored = new List<string>();
        try
        {
            var client = new SecretClient(new Uri(vaultUrl), global::Common.Fabric.Security.AzureCredentialFactory.Create());
            await client.SetSecretAsync("FNB-CLIENT-ID", request.ClientId.Trim(), cancellationToken);
            stored.Add("FNB-CLIENT-ID");
            await client.SetSecretAsync("FNB-CLIENT-SECRET", request.ClientSecret.Trim(), cancellationToken);
            stored.Add("FNB-CLIENT-SECRET");

            var baseUrl = string.IsNullOrWhiteSpace(request.BaseUrl)
                ? "https://api.p.fnb.co.za/apigateway"
                : request.BaseUrl.Trim().TrimEnd('/');
            await client.SetSecretAsync("FNB-API-BASE-URL", baseUrl, cancellationToken);
            stored.Add("FNB-API-BASE-URL");
        }
        catch (Exception ex)
        {
            _logger.LogError(
                ex,
                "FNB portal credential store failed. CorrelationId={CorrelationId} Vault={Vault}",
                correlationId,
                vaultName);
            return new FnbPortalCredentialStoreResult
            {
                Success = false,
                CorrelationId = correlationId,
                KeyVaultName = vaultName,
                Message = "Failed to store credentials in Key Vault. Check API managed identity RBAC on koreconfigsa.",
            };
        }

        await _auditTrail.LogAsync("FNB_PORTAL_CREDENTIALS_STORED", new
        {
            correlationId,
            keyVaultName = vaultName,
            storedSecretNames = stored,
            operatorEmail = operatorEmail ?? "portal-upload",
            timestamp = DateTime.UtcNow,
        });

        _logger.LogInformation(
            "FNB portal credentials stored in Key Vault. CorrelationId={CorrelationId} Secrets={SecretCount}",
            correlationId,
            stored.Count);

        return new FnbPortalCredentialStoreResult
        {
            Success = true,
            CorrelationId = correlationId,
            KeyVaultName = vaultName,
            StoredSecretNames = stored.ToArray(),
            Message = "Credentials stored in Key Vault. Restart korenet-api or wait for CSI sync, then verify with GET /api/v1/fnb/portal/credentials/status.",
            Status = await GetStatusAsync(cancellationToken),
        };
    }

    private string ResolveKeyVaultName() =>
        _configuration["FnbPortal:KeyVaultName"]
        ?? _configuration["fnbBankCredentials:keyVaultName"]
        ?? "koreconfigsa";

    private bool HasBaseUrlConfigured()
    {
        var url = FnbApiCredentialResolver.ResolveBaseUrl(_configuration);
        return !string.IsNullOrWhiteSpace(url);
    }
}
