using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using global::Common.Fabric.Audit;
using KoreNet.API.Services;

namespace KoreNet.API.Services.StandardBank;

public sealed class StandardBankPortalCredentialsService : IStandardBankPortalCredentialsService
{
    public const string ConfirmationPhraseRequired = "CONFIRM STANDARD BANK PORTAL CREDENTIALS";

    private readonly IConfiguration _configuration;
    private readonly ILogger<StandardBankPortalCredentialsService> _logger;
    private readonly IAuditTrail _auditTrail;

    public StandardBankPortalCredentialsService(
        IConfiguration configuration,
        ILogger<StandardBankPortalCredentialsService> logger,
        IAuditTrail auditTrail)
    {
        _configuration = configuration;
        _logger = logger;
        _auditTrail = auditTrail;
    }

    public Task<StandardBankPortalCredentialStatus> GetStatusAsync(CancellationToken cancellationToken = default)
    {
        var status = new StandardBankPortalCredentialStatus
        {
            ClientIdConfigured = !string.IsNullOrWhiteSpace(StandardBankApiCredentialResolver.ResolveClientId(_configuration)),
            ClientSecretConfigured = !string.IsNullOrWhiteSpace(StandardBankApiCredentialResolver.ResolveClientSecret(_configuration)),
            ApiKeyConfigured = !string.IsNullOrWhiteSpace(StandardBankApiCredentialResolver.ResolveApiKey(_configuration)),
            BaseUrlConfigured = HasBaseUrlConfigured(),
            KeyVaultName = ResolveKeyVaultName(),
        };
        return Task.FromResult(status);
    }

    public async Task<StandardBankPortalCredentialStoreResult> StoreAsync(
        StandardBankPortalCredentialsStoreRequest request,
        string? operatorEmail,
        CancellationToken cancellationToken = default)
    {
        var correlationId = string.IsNullOrWhiteSpace(request.CorrelationId)
            ? $"SB-CRED-{Guid.NewGuid():N}"[..24]
            : request.CorrelationId.Trim();

        if (!string.Equals(
                request.ConfirmationPhrase?.Trim(),
                ConfirmationPhraseRequired,
                StringComparison.Ordinal))
        {
            return new StandardBankPortalCredentialStoreResult
            {
                Success = false,
                CorrelationId = correlationId,
                Message = $"Confirmation phrase must be exactly: {ConfirmationPhraseRequired}",
            };
        }

        if (string.IsNullOrWhiteSpace(request.ClientId)
            || string.IsNullOrWhiteSpace(request.ClientSecret)
            || string.IsNullOrWhiteSpace(request.ApiKey))
        {
            return new StandardBankPortalCredentialStoreResult
            {
                Success = false,
                CorrelationId = correlationId,
                Message = "clientId, clientSecret, and apiKey are required.",
            };
        }

        var vaultName = ResolveKeyVaultName();
        var vaultUrl = _configuration["Azure:KeyVault:Url"]
            ?? $"https://{vaultName}.vault.azure.net";

        var stored = new List<string>();
        try
        {
            var client = new SecretClient(new Uri(vaultUrl), new DefaultAzureCredential());
            await client.SetSecretAsync("STANDARD-BANK-CLIENT-ID", request.ClientId.Trim(), cancellationToken);
            stored.Add("STANDARD-BANK-CLIENT-ID");
            await client.SetSecretAsync("STANDARD-BANK-CLIENT-SECRET", request.ClientSecret.Trim(), cancellationToken);
            stored.Add("STANDARD-BANK-CLIENT-SECRET");
            await client.SetSecretAsync("STANDARD-BANK-API-KEY", request.ApiKey.Trim(), cancellationToken);
            stored.Add("STANDARD-BANK-API-KEY");

            var baseUrl = string.IsNullOrWhiteSpace(request.BaseUrl)
                ? "https://api.standardbank.co.za/open-banking/v3.1"
                : request.BaseUrl.Trim().TrimEnd('/');
            await client.SetSecretAsync("STANDARD-BANK-API-BASE-URL", baseUrl, cancellationToken);
            stored.Add("STANDARD-BANK-API-BASE-URL");
        }
        catch (Exception ex)
        {
            _logger.LogError(
                ex,
                "Standard Bank portal credential store failed. CorrelationId={CorrelationId} Vault={Vault}",
                correlationId,
                vaultName);
            return new StandardBankPortalCredentialStoreResult
            {
                Success = false,
                CorrelationId = correlationId,
                KeyVaultName = vaultName,
                Message = "Failed to store credentials in Key Vault. Check API managed identity RBAC on koreconfigsa.",
            };
        }

        await _auditTrail.LogAsync("STANDARD_BANK_PORTAL_CREDENTIALS_STORED", new
        {
            correlationId,
            keyVaultName = vaultName,
            storedSecretNames = stored,
            operatorEmail = operatorEmail ?? "portal-upload",
            timestamp = DateTime.UtcNow,
        });

        var status = await GetStatusAsync(cancellationToken);
        return new StandardBankPortalCredentialStoreResult
        {
            Success = true,
            CorrelationId = correlationId,
            KeyVaultName = vaultName,
            StoredSecretNames = stored.ToArray(),
            Message = "Standard Bank H2H credentials stored in Key Vault.",
            Status = status,
        };
    }

    private bool HasBaseUrlConfigured()
    {
        var url = StandardBankApiCredentialResolver.ResolveBaseUrl(_configuration);
        return !string.IsNullOrWhiteSpace(url);
    }

    private string ResolveKeyVaultName() =>
        _configuration["Azure:KeyVault:Name"]
        ?? _configuration["KeyVault:Name"]
        ?? "koreconfigsa";
}
