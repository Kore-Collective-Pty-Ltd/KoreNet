using System.Security.Claims;
using System.Security.Cryptography;
using System.Text;
using System.Text.Encodings.Web;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using Microsoft.AspNetCore.Authentication;
using Microsoft.Extensions.Options;

namespace KoreNet.API.Auth;

public interface ISovereignHealthProbeKeySource
{
    Task<string?> GetKeyAsync(CancellationToken ct);
}

public sealed class SovereignHealthProbeKeySource : ISovereignHealthProbeKeySource
{
    private readonly SecretClient _client;
    private readonly ILogger<SovereignHealthProbeKeySource> _logger;
    private readonly SemaphoreSlim _refreshLock = new(1, 1);
    private string? _key;
    private DateTimeOffset _refreshAt;

    public SovereignHealthProbeKeySource(IConfiguration configuration, ILogger<SovereignHealthProbeKeySource> logger)
    {
        var vaultUri = configuration["SovereignHealthProbe:VaultUri"] ?? "https://koreconfigsa.vault.azure.net/";
        _client = new SecretClient(new Uri(vaultUri), new DefaultAzureCredential(new DefaultAzureCredentialOptions
        {
            ExcludeEnvironmentCredential = true
        }));
        _logger = logger;
    }

    public async Task<string?> GetKeyAsync(CancellationToken ct)
    {
        await _refreshLock.WaitAsync(ct);
        try
        {
            var now = DateTimeOffset.UtcNow;
            if (now < _refreshAt)
                return _key;

            _key = null;
            _refreshAt = now.AddMinutes(1);
            try
            {
                var secret = (await _client.GetSecretAsync("SOVEREIGN-HEALTH-PROBE-KEY", cancellationToken: ct)).Value;
                if (secret.Properties.Enabled == false
                    || secret.Properties.NotBefore > now
                    || secret.Properties.ExpiresOn <= now
                    || secret.Value.Length < 32)
                    return null;

                _key = secret.Value;
                _refreshAt = secret.Properties.ExpiresOn is { } expires && expires < now.AddMinutes(5)
                    ? expires : now.AddMinutes(5);
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                _logger.LogWarning("Sovereign health probe key unavailable ({ErrorType}); authentication denied", ex.GetType().Name);
            }
            return _key;
        }
        finally
        {
            _refreshLock.Release();
        }
    }
}

public sealed class SovereignHealthProbeAuthenticationHandler : AuthenticationHandler<AuthenticationSchemeOptions>
{
    public const string SchemeName = "SovereignHealthProbe";
    public const string HeaderName = "X-Sovereign-Health-Probe-Key";
    public const string HealthPath = "/api/v1/sovereign/stack/health";
    private readonly ISovereignHealthProbeKeySource _keys;

    public SovereignHealthProbeAuthenticationHandler(
        IOptionsMonitor<AuthenticationSchemeOptions> options, ILoggerFactory logger,
        UrlEncoder encoder, ISovereignHealthProbeKeySource keys) : base(options, logger, encoder)
    {
        _keys = keys;
    }

    protected override async Task<AuthenticateResult> HandleAuthenticateAsync()
    {
        if (!HttpMethods.IsGet(Request.Method)
            || !string.Equals(Request.Path.Value, HealthPath, StringComparison.Ordinal)
            || Request.PathBase.HasValue)
            return AuthenticateResult.NoResult();

        if (!Request.Headers.TryGetValue(HeaderName, out var values) || values.Count != 1)
            return AuthenticateResult.NoResult();

        var presented = values[0];
        if (string.IsNullOrWhiteSpace(presented) || presented.Length > 256)
            return AuthenticateResult.Fail("Invalid health probe credential.");

        var expected = await _keys.GetKeyAsync(Context.RequestAborted);
        if (string.IsNullOrEmpty(expected)
            || !CryptographicOperations.FixedTimeEquals(
                SHA256.HashData(Encoding.UTF8.GetBytes(presented)),
                SHA256.HashData(Encoding.UTF8.GetBytes(expected))))
            return AuthenticateResult.Fail("Invalid health probe credential.");

        var identity = new ClaimsIdentity(new[]
        {
            new Claim(ClaimTypes.Name, "sovereign-health-probe"),
            new Claim("auth_method", "health-probe-key"),
            new Claim("permission", "sovereign.health.read")
        }, SchemeName);
        return AuthenticateResult.Success(new AuthenticationTicket(new ClaimsPrincipal(identity), SchemeName));
    }
}
