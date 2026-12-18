using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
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
    /// authenticate its hub-router calls with a tenant-registered agent API key,
    /// WITHOUT weakening any other endpoint. This scheme is opt-in per-controller via
    /// [Authorize(AuthenticationSchemes = "Bearer,AgentApiKey")], so it can never
    /// authenticate payments / vault / settlement — those keep JWT-only.
    ///
    /// Security posture:
    ///   - Keys sourced from configuration ("AgentAuthKey" / env KORENET_AGENT_AUTH_KEY,
    ///     comma-separated) and/or Key Vault secrets named by "AgentAuthKeySecretNames"
    ///     (comma-separated; default AGENT-AUTH-KEY). Never hardcoded. Accepting more
    ///     than one key lets the gateway and the M365 vault registration hold different
    ///     secrets, and makes rotation non-breaking.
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

        // Keyed by vault URI + secret names: an unkeyed cache would serve keys read for one
        // configuration to a handler configured against a different vault or secret set.
        private static readonly ConcurrentDictionary<string, (string[] Keys, DateTimeOffset ExpiresAt)> CachedVaultKeys = new(StringComparer.Ordinal);

        private readonly string[] _inlineKeys;
        private readonly SecretClient? _secretClient;
        private readonly string[] _secretNames;
        private readonly string _vaultCacheKey = string.Empty;

        public AgentApiKeyAuthenticationHandler(
            IOptionsMonitor<AuthenticationSchemeOptions> options,
            ILoggerFactory logger,
            UrlEncoder encoder,
            IConfiguration configuration)
            : base(options, logger, encoder)
        {
            _inlineKeys = SplitCsv(
                configuration["AgentAuthKey"]
                ?? Environment.GetEnvironmentVariable("KORENET_AGENT_AUTH_KEY"));

            // Several names are accepted so a key rotation, or a second registered key
            // (the M365 vault registration and the gateway can hold different secrets),
            // does not require a redeploy to authenticate.
            var explicitSecretNames = configuration["AgentAuthKeySecretNames"];
            _secretNames = SplitCsv(
                explicitSecretNames
                ?? configuration["AgentAuthKeySecretName"]
                ?? "AGENT-AUTH-KEY");

            // Vault is consulted when no inline key is configured, or when an operator
            // explicitly lists secret names in order to accept more than one key.
            var useVault = _inlineKeys.Length == 0 || !string.IsNullOrWhiteSpace(explicitSecretNames);
            var vaultUri = configuration["AgentAuthKeyVaultUri"]
                ?? Environment.GetEnvironmentVariable("AZURE_KEYVAULT_URI")
                ?? "https://koreconfigsa.vault.azure.net/";
            if (useVault && _secretNames.Length > 0 && Uri.TryCreate(vaultUri, UriKind.Absolute, out var parsedVaultUri))
            {
                _secretClient = new SecretClient(
                    parsedVaultUri,
                    new DefaultAzureCredential(new DefaultAzureCredentialOptions
                    {
                        ExcludeEnvironmentCredential = true
                    }));
                _vaultCacheKey = $"{parsedVaultUri.AbsoluteUri}|{string.Join(',', _secretNames)}";
            }
        }

        protected override async Task<AuthenticateResult> HandleAuthenticateAsync()
        {
            var presented = ExtractPresentedKey();
            if (string.IsNullOrEmpty(presented))
                return AuthenticateResult.NoResult();

            // Non-short-circuiting so the comparison cost does not depend on which key matched.
            var matched = false;
            foreach (var candidate in _inlineKeys)
                matched |= FixedTimeEquals(presented, candidate);

            if (!matched)
            {
                foreach (var candidate in await GetVaultKeysAsync())
                    matched |= FixedTimeEquals(presented, candidate);
            }

            if (!matched)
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

        private async Task<string[]> GetVaultKeysAsync()
        {
            if (_secretClient is null)
                return Array.Empty<string>();

            var now = DateTimeOffset.UtcNow;
            if (CachedVaultKeys.TryGetValue(_vaultCacheKey, out var cached) && now < cached.ExpiresAt)
                return cached.Keys;

            await SecretRefreshLock.WaitAsync(Context.RequestAborted);
            try
            {
                now = DateTimeOffset.UtcNow;
                if (CachedVaultKeys.TryGetValue(_vaultCacheKey, out cached) && now < cached.ExpiresAt)
                    return cached.Keys;

                var keys = new List<string>();
                foreach (var name in _secretNames)
                {
                    try
                    {
                        var response = await _secretClient.GetSecretAsync(name, cancellationToken: Context.RequestAborted);
                        var value = response.Value.Value;
                        if (!string.IsNullOrWhiteSpace(value))
                            keys.Add(value.Trim());
                    }
                    catch (Exception ex)
                    {
                        // One unreadable secret must not disable the others.
                        Logger.LogError(ex, "Agent API key secret {SecretName} could not be read; it will not be accepted", name);
                    }
                }

                var resolved = keys.ToArray();
                CachedVaultKeys[_vaultCacheKey] = (resolved, now.AddMinutes(5));
                return resolved;
            }
            finally
            {
                SecretRefreshLock.Release();
            }
        }

        private static string[] SplitCsv(string? value) =>
            string.IsNullOrWhiteSpace(value)
                ? Array.Empty<string>()
                : value.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);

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
