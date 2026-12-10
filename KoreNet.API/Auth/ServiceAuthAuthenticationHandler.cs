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
    /// Service-to-service authentication scheme for machine callers
    /// (cronjobs, orchestrators, internal mesh, Sentinel surfaces) per
    /// docs/SERVICE-AUTH-CONTRACT-PROPOSAL-2026-11-25.md.
    ///
    /// Callers present two headers:
    ///   X-Service-Name: logical service identity (e.g. "genesis-orchestrator")
    ///   X-Service-Key:  per-service secret
    ///
    /// Keys resolve from environment variables
    ///   KORENET_SERVICE_KEY_<NAME> (name uppercased, non-alphanumeric → '_')
    /// or Key Vault secrets named SERVICE-KEY-&lt;NAME&gt; when
    /// ServiceAuth:VaultUri / AZURE_KEY_VAULT_URI is configured. Keys are
    /// compared constant-time; scopes come from
    /// ServiceAuth:Scopes:&lt;name&gt; (comma-separated, default "service").
    ///
    /// On success issues a principal with service_name, auth_method=service-key
    /// and the configured scope claims. Missing headers → NoResult (additive,
    /// never blocks JWT); wrong key → Fail for this scheme only.
    /// </summary>
    public sealed class ServiceAuthAuthenticationHandler
        : AuthenticationHandler<AuthenticationSchemeOptions>
    {
        public const string SchemeName = "ServiceAuth";

        private static readonly ConcurrentDictionary<string, (string? Key, DateTimeOffset ExpiresAt)> VaultKeyCache = new(StringComparer.Ordinal);
        private static readonly SemaphoreSlim VaultRefreshLock = new(1, 1);

        private readonly IConfiguration _configuration;
        private readonly SecretClient? _secretClient;

        public ServiceAuthAuthenticationHandler(
            IOptionsMonitor<AuthenticationSchemeOptions> options,
            ILoggerFactory logger,
            UrlEncoder encoder,
            IConfiguration configuration)
            : base(options, logger, encoder)
        {
            _configuration = configuration;
            var vaultUri = configuration["ServiceAuth:VaultUri"]
                ?? Environment.GetEnvironmentVariable("AZURE_KEY_VAULT_URI");
            if (!string.IsNullOrWhiteSpace(vaultUri) &&
                Uri.TryCreate(vaultUri, UriKind.Absolute, out var parsed))
            {
                _secretClient = new SecretClient(
                    parsed,
                    new DefaultAzureCredential(new DefaultAzureCredentialOptions
                    {
                        ExcludeEnvironmentCredential = true
                    }));
            }
        }

        protected override async Task<AuthenticateResult> HandleAuthenticateAsync()
        {
            var serviceName = Request.Headers["X-Service-Name"].ToString().Trim();
            var presentedKey = Request.Headers["X-Service-Key"].ToString().Trim();
            if (string.IsNullOrEmpty(serviceName) || string.IsNullOrEmpty(presentedKey))
                return AuthenticateResult.NoResult();

            if (!IsValidServiceName(serviceName))
                return AuthenticateResult.Fail("Service name contains unsupported characters.");

            var expected = await ResolveServiceKeyAsync(serviceName);
            if (expected is null)
            {
                Logger.LogWarning(
                    "ServiceAuth: no key configured for service '{ServiceName}' — refusing",
                    serviceName);
                return AuthenticateResult.Fail("Service is not provisioned for service auth.");
            }

            if (!FixedTimeEquals(presentedKey, expected))
                return AuthenticateResult.Fail("Service key mismatch.");

            var identity = new ClaimsIdentity(SchemeName);
            identity.AddClaim(new Claim(ClaimTypes.Name, serviceName));
            identity.AddClaim(new Claim("auth_method", "service-key"));
            identity.AddClaim(new Claim("service_name", serviceName));
            identity.AddClaim(new Claim(ClaimTypes.Role, "service"));
            foreach (var scope in ResolveScopes(serviceName))
            {
                identity.AddClaim(new Claim("scope", scope));
                identity.AddClaim(new Claim("permission", scope));
            }

            return AuthenticateResult.Success(
                new AuthenticationTicket(new ClaimsPrincipal(identity), SchemeName));
        }

        private IEnumerable<string> ResolveScopes(string serviceName)
        {
            var configured = _configuration[$"ServiceAuth:Scopes:{serviceName}"];
            if (string.IsNullOrWhiteSpace(configured))
            {
                yield return "service";
                yield break;
            }

            foreach (var scope in configured.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries))
            {
                yield return scope;
            }
        }

        private async Task<string?> ResolveServiceKeyAsync(string serviceName)
        {
            // 1. Environment variable: KORENET_SERVICE_KEY_<NORMALIZED_NAME>
            var envName = "KORENET_SERVICE_KEY_" + Normalize(serviceName);
            var envValue = Environment.GetEnvironmentVariable(envName);
            if (!string.IsNullOrWhiteSpace(envValue))
                return envValue.Trim();

            // 2. Configuration fallback (non-secret config only — real keys belong
            //    in env/Key Vault; config is accepted for dev parity with AgentAuthKey).
            var cfgValue = _configuration[$"ServiceAuth:Keys:{serviceName}"];
            if (!string.IsNullOrWhiteSpace(cfgValue))
                return cfgValue.Trim();

            // 3. Key Vault secret SERVICE-KEY-<NAME>
            if (_secretClient is not null)
            {
                var secretName = "SERVICE-KEY-" + serviceName.ToUpperInvariant();
                var now = DateTimeOffset.UtcNow;
                if (VaultKeyCache.TryGetValue(secretName, out var cached) && now < cached.ExpiresAt)
                    return cached.Key;

                await VaultRefreshLock.WaitAsync(Context.RequestAborted);
                try
                {
                    now = DateTimeOffset.UtcNow;
                    if (VaultKeyCache.TryGetValue(secretName, out cached) && now < cached.ExpiresAt)
                        return cached.Key;

                    try
                    {
                        var response = await _secretClient.GetSecretAsync(secretName, cancellationToken: Context.RequestAborted);
                        var value = response.Value.Value;
                        VaultKeyCache[secretName] = (string.IsNullOrWhiteSpace(value) ? null : value.Trim(), now.AddMinutes(5));
                        return VaultKeyCache[secretName].Key;
                    }
                    catch (Exception ex)
                    {
                        Logger.LogWarning(ex,
                            "ServiceAuth: Key Vault secret {SecretName} unreadable for service '{ServiceName}'",
                            secretName, serviceName);
                        VaultKeyCache[secretName] = (null, now.AddMinutes(1));
                        return null;
                    }
                }
                finally
                {
                    VaultRefreshLock.Release();
                }
            }

            return null;
        }

        private static bool IsValidServiceName(string name)
        {
            if (string.IsNullOrWhiteSpace(name) || name.Length > 64)
                return false;
            foreach (var c in name)
            {
                if (!char.IsLetterOrDigit(c) && c is not '-' and not '_' and not '.')
                    return false;
            }
            return true;
        }

        private static string Normalize(string name)
        {
            var chars = name.ToUpperInvariant().ToCharArray();
            for (var i = 0; i < chars.Length; i++)
            {
                if (!char.IsLetterOrDigit(chars[i]))
                    chars[i] = '_';
            }
            return new string(chars);
        }

        private static bool FixedTimeEquals(string a, string b)
        {
            var ba = System.Text.Encoding.UTF8.GetBytes(a);
            var bb = System.Text.Encoding.UTF8.GetBytes(b);
            return System.Security.Cryptography.CryptographicOperations.FixedTimeEquals(ba, bb);
        }
    }
}
