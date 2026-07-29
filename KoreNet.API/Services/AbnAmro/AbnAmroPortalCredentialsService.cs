using global::Common.Fabric.Audit;

namespace KoreNet.API.Services.AbnAmro;

public sealed class AbnAmroPortalCredentialsService : IAbnAmroPortalCredentialsService
{
    public const string ConfirmationPhraseRequired = "CONFIRM ABN AMRO PORTAL CREDENTIALS";

    private readonly IConfiguration _configuration;
    private readonly IAbnAmroCredentialProvider _credentialProvider;
    private readonly ILogger<AbnAmroPortalCredentialsService> _logger;
    private readonly IAuditTrail _auditTrail;

    public AbnAmroPortalCredentialsService(
        IConfiguration configuration,
        IAbnAmroCredentialProvider credentialProvider,
        ILogger<AbnAmroPortalCredentialsService> logger,
        IAuditTrail auditTrail)
    {
        _configuration = configuration;
        _credentialProvider = credentialProvider;
        _logger = logger;
        _auditTrail = auditTrail;
    }

    public async Task<AbnAmroPortalCredentialStatus> GetStatusAsync(CancellationToken cancellationToken = default)
    {
        var production = await _credentialProvider.GetAsync(AbnAmroRail.Production, cancellationToken);
        var sandbox = await _credentialProvider.GetAsync(AbnAmroRail.Sandbox, cancellationToken);
        var status = new AbnAmroPortalCredentialStatus
        {
            ClientIdConfigured = Has(production.ClientId),
            ClientSecretConfigured = Has(production.ClientSecret),
            ApiKeyConfigured = Has(production.ApiKey),
            BaseUrlConfigured = Has(production.BaseUrl),
            SandboxClientIdConfigured = Has(sandbox.ClientId),
            SandboxClientSecretConfigured = Has(sandbox.ClientSecret),
            SandboxApiKeyConfigured = Has(sandbox.ApiKey),
            SandboxBaseUrlConfigured = Has(sandbox.BaseUrl),
            KeyVaultName = ResolveKeyVaultName(),
        };

        return status;
    }

    public async Task<AbnAmroPortalCredentialStoreResult> StoreAsync(
        AbnAmroPortalCredentialsStoreRequest request,
        string? operatorEmail,
        CancellationToken cancellationToken = default)
    {
        var correlationId = string.IsNullOrWhiteSpace(request.CorrelationId)
            ? Guid.NewGuid().ToString()
            : request.CorrelationId.Trim();

        var rail = AbnAmroApiCredentialResolver.ParseRail(request.Rail);
        var vaultName = ResolveKeyVaultName();

        if (!string.Equals(request.ConfirmationPhrase?.Trim(), ConfirmationPhraseRequired, StringComparison.Ordinal))
        {
            return Failure(correlationId, rail, vaultName,
                $"Confirmation phrase must be exactly: {ConfirmationPhraseRequired}");
        }

        if (!Has(request.ClientId) || !Has(request.ClientSecret) || !Has(request.ApiKey))
        {
            return Failure(correlationId, rail, vaultName,
                "clientId, clientSecret and apiKey are all required.");
        }

        var baseUrl = Has(request.BaseUrl)
            ? request.BaseUrl!.Trim().TrimEnd('/')
            : AbnAmroApiCredentialResolver.ResolveBaseUrl(_configuration, rail);

        if (!Uri.TryCreate(baseUrl, UriKind.Absolute, out var parsed)
            || (parsed.Scheme != Uri.UriSchemeHttps && parsed.Scheme != Uri.UriSchemeHttp))
        {
            return Failure(correlationId, rail, vaultName, "baseUrl must be an absolute http(s) URL.");
        }

        string[] stored;

        try
        {
            stored = await _credentialProvider.StoreAsync(
                rail,
                request.ClientId.Trim(),
                request.ClientSecret.Trim(),
                request.ApiKey!.Trim(),
                baseUrl,
                cancellationToken);
        }
        catch (Exception ex)
        {
            _logger.LogError(
                ex,
                "ABN AMRO portal credential store failed. CorrelationId={CorrelationId} Rail={Rail} Vault={Vault}",
                correlationId,
                rail,
                vaultName);

            return Failure(correlationId, rail, vaultName,
                "Failed to store credentials in Key Vault. Check the API workload identity has "
                + "Key Vault Secrets Officer on " + vaultName + ".");
        }

        await _auditTrail.LogAsync("ABN_AMRO_PORTAL_CREDENTIALS_STORED", new
        {
            correlationId,
            rail = AbnAmroApiCredentialResolver.RailName(rail),
            keyVaultName = vaultName,
            storedSecretNames = stored,
            operatorEmail = operatorEmail ?? "portal-upload",
            timestamp = DateTime.UtcNow,
        });

        var status = await GetStatusAsync(cancellationToken);
        return new AbnAmroPortalCredentialStoreResult
        {
            Success = true,
            CorrelationId = correlationId,
            Rail = AbnAmroApiCredentialResolver.RailName(rail),
            KeyVaultName = vaultName,
            StoredSecretNames = stored,
            Message = $"ABN AMRO {AbnAmroApiCredentialResolver.RailName(rail)} credentials stored in Key Vault.",
            Status = status,
        };
    }

    private string ResolveKeyVaultName() =>
        _configuration["Azure:KeyVault:Name"]
        ?? Environment.GetEnvironmentVariable("KEYVAULT_NAME")
        ?? "koreconfigsa";

    private AbnAmroPortalCredentialStoreResult Failure(
        string correlationId,
        AbnAmroRail rail,
        string vaultName,
        string message) => new()
        {
            Success = false,
            CorrelationId = correlationId,
            Rail = AbnAmroApiCredentialResolver.RailName(rail),
            KeyVaultName = vaultName,
            Message = message,
        };

    private static bool Has(string? value) => !string.IsNullOrWhiteSpace(value);
}
