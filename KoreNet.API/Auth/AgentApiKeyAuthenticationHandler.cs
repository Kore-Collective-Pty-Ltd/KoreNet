using System;
using System.Security.Claims;
using System.Text.Encodings.Web;
using System.Threading.Tasks;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using Microsoft.AspNetCore.Authentication;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreNet.API.Auth
{
    /// <summary>
    /// Isolated, read-only authentication scheme for the KoreNet Sovereign Gateway
    /// hub-router / discovery endpoints (api/v1/mcp, api/v1/mesh, api/v1/controlplane).
    ///
    /// Purpose: let the M365 Copilot declarative-agent API plugin (ApiKeyPluginVault)
    /// authenticate its hub-router calls with a single tenant-registered agent API key,
    /// WITHOUT weakening any other endpoint. This scheme is opt-in per-controller via
    /// [Authorize(AuthenticationSchemes = "Bearer,AgentApiKey")], so it can never
    /// authenticate payments / vault / settlement — those keep JWT-only.
    ///
    /// Security posture:
    ///   - Key sourced from configuration ("AgentAuthKey" / env KORENET_AGENT_AUTH_KEY),
    ///     which is populated from Key Vault (secret AGENT-AUTH-KEY) at deploy time.
    ///     Never hardcoded.
    ///   - Constant-time comparison (no early-exit timing oracle).
    ///   - Issues a minimal READ-ONLY principal (role agent-hub-readonly). It carries
    ///     no transfers/vault/settlement permissions.
    ///   - On absence/mismatch returns NoResult (not Fail) so the JWT bearer scheme
    ///     still gets its chance — additive, never blocking existing auth.
    /// </summary>
    public sealed class AgentApiKeyAuthenticationHandler
        : AuthenticationHandler<AuthenticationSchemeOptions>
    {
        public const string SchemeName = "AgentApiKey";

        // Headers the key may arrive in. The OpenAPI apiKey securityScheme picks one
        // (X-Api-Key is the canonical choice); the others are accepted defensively so
        // the gateway is robust to the exact registration header. In addition to these,
        // the M365 Copilot ApiKeyPluginVault runtime transmits the tenant-registered
        // key as "Authorization: Bearer <key>" (regardless of the OpenAPI apiKey header
        // name), so ExtractPresentedKey also treats a Bearer value as a candidate key.
        private static readonly string[] CandidateHeaders =
        {
            "X-Api-Key", "Api-Key", "X-Agent-Auth-Key"
        };

        private static readonly SemaphoreSlim SecretRefreshLock = new(1, 1);
        private static string? _cachedVaultKey;
        private static DateTimeOffset _vaultKeyExpiresAt;

        private readonly string? _configuredKey;
        private readonly SecretClient? _secretClient;
        private readonly string _secretName;

        public AgentApiKeyAuthenticationHandler(
            IOptionsMonitor<AuthenticationSchemeOptions> options,
            ILoggerFactory logger,
            UrlEncoder encoder,
            IConfiguration configuration)
            : base(options, logger, encoder)
        {
            _configuredKey =
                configuration["AgentAuthKey"]
                ?? Environment.GetEnvironmentVariable("KORENET_AGENT_AUTH_KEY");

            _secretName = configuration["AgentAuthKeySecretName"] ?? "AGENT-AUTH-KEY";
            if (string.IsNullOrWhiteSpace(_configuredKey))
            {
                var vaultUri = configuration["AgentAuthKeyVaultUri"]
                    ?? Environment.GetEnvironmentVariable("AZURE_KEYVAULT_URI")
                    ?? "https://koreconfigsa.vault.azure.net/";
                _secretClient = new SecretClient(
                    new Uri(vaultUri),
                    new DefaultAzureCredential(new DefaultAzureCredentialOptions
                    {
                        ExcludeEnvironmentCredential = true
                    }));
            }
        }

        protected override async Task<AuthenticateResult> HandleAuthenticateAsync()
        {
            var presented = ExtractPresentedKey();
            if (string.IsNullOrEmpty(presented))
                return AuthenticateResult.NoResult();

            var configuredKey = _configuredKey ?? await GetVaultKeyAsync();
            if (string.IsNullOrWhiteSpace(configuredKey))
                return AuthenticateResult.NoResult();

            if (!FixedTimeEquals(presented, configuredKey))
                return AuthenticateResult.NoResult();

            var identity = new ClaimsIdentity(SchemeName);
            identity.AddClaim(new Claim(ClaimTypes.Name, "korenet-agent-hub"));
            identity.AddClaim(new Claim("auth_method", "agent-api-key"));
            identity.AddClaim(new Claim(ClaimTypes.Role, "agent-hub-readonly"));
            identity.AddClaim(new Claim("permission", "hub.read"));

            var principal = new ClaimsPrincipal(identity);
            var ticket = new AuthenticationTicket(principal, SchemeName);
            return AuthenticateResult.Success(ticket);
        }

        private async Task<string?> GetVaultKeyAsync()
        {
            if (_secretClient is null)
                return null;

            var now = DateTimeOffset.UtcNow;
            if (!string.IsNullOrWhiteSpace(_cachedVaultKey) && now < _vaultKeyExpiresAt)
                return _cachedVaultKey;

            await SecretRefreshLock.WaitAsync(Context.RequestAborted);
            try
            {
                now = DateTimeOffset.UtcNow;
                if (!string.IsNullOrWhiteSpace(_cachedVaultKey) && now < _vaultKeyExpiresAt)
                    return _cachedVaultKey;

                var response = await _secretClient.GetSecretAsync(_secretName, cancellationToken: Context.RequestAborted);
                _cachedVaultKey = response.Value.Value;
                _vaultKeyExpiresAt = now.AddMinutes(5);
                return _cachedVaultKey;
            }
            catch (Exception ex)
            {
                Logger.LogError(ex, "Agent API key retrieval from Key Vault failed; authentication remains fail-closed");
                return null;
            }
            finally
            {
                SecretRefreshLock.Release();
            }
        }

        private string? ExtractPresentedKey()
        {
            foreach (var header in CandidateHeaders)
            {
                var v = Request.Headers[header].ToString();
                if (!string.IsNullOrWhiteSpace(v))
                    return v.Trim();
            }

            // M365 Copilot ApiKeyPluginVault sends the key as "Authorization: Bearer <key>".
            // Treat the Bearer value as a candidate key. If it is actually a JWT for the
            // Bearer scheme, it simply won't match the configured agent key and this
            // handler returns NoResult (the JWT bearer scheme already had/gets its turn).
            var authorization = Request.Headers["Authorization"].ToString();
            if (!string.IsNullOrWhiteSpace(authorization))
            {
                const string bearerPrefix = "Bearer ";
                if (authorization.StartsWith(bearerPrefix, StringComparison.OrdinalIgnoreCase))
                {
                    var token = authorization.Substring(bearerPrefix.Length).Trim();
                    if (!string.IsNullOrWhiteSpace(token))
                        return token;
                }
            }

            return null;
        }

        private static bool FixedTimeEquals(string a, string b)
        {
            var ba = System.Text.Encoding.UTF8.GetBytes(a);
            var bb = System.Text.Encoding.UTF8.GetBytes(b);
            return System.Security.Cryptography.CryptographicOperations.FixedTimeEquals(ba, bb);
        }
    }
}
