using System;
using System.Collections.Generic;
using System.IdentityModel.Tokens.Jwt;
using System.Net.Http;
using System.Security.Claims;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Configuration;
using Microsoft.Extensions.Configuration;
using Microsoft.IdentityModel.Tokens;

namespace Common.Fabric.Auth
{
    /// <summary>
    /// Shared Microsoft 365 (Entra ID) OAuth2 authorization-code login flow for KoreNet
    /// browser portals (card portal, VIP/universal portal). Credentials are resolved via
    /// the canonical <see cref="EntraSecretResolver"/> (AzureAd:* / MicrosoftGraph:* /
    /// AZURE_AD_* / M365_* / GRAPH_* env / Key Vault) — never hardcoded. On a verified
    /// sign-in the caller mints the standard KoreNet session JWT (<see cref="MintSessionJwt"/>)
    /// so the existing <c>korenet_auth</c> cookie / bearer-token pipeline is reused unchanged.
    ///
    /// Additive and fail-safe: when Entra credentials are not configured the login endpoint
    /// returns a 503-style signal and the existing email/password path is unaffected.
    /// </summary>
    public static class M365LoginFlow
    {
        /// <summary>Default session roles granted to an M365-authenticated portal user
        /// (mirrors the standard KoreNet session token claims).</summary>
        public const string DefaultSessionRoles =
            "vault.read,vault.write,accounts.read,accounts.write,transfers.read,transfers.write,cards.read,cards.write,korepulse.read,koreid.read,ai.read,monitoring.read,orchestration.read";

        /// <summary>Verified identity extracted from the Entra id_token.</summary>
        public sealed record M365Identity(string Email, string Upn, string Name, string TenantId);

        public static bool IsConfigured(IConfiguration configuration) =>
            !string.IsNullOrWhiteSpace(EntraSecretResolver.ResolveTenantId(configuration)) &&
            !string.IsNullOrWhiteSpace(EntraSecretResolver.ResolveClientId(configuration));

        /// <summary>
        /// The tenant the platform will accept sign-ins from. Defaults to the configured
        /// app-registration tenant (single-tenant restriction), overridable via
        /// M365_ALLOWED_TENANT_ID for scenarios where the sign-in tenant differs from the
        /// app tenant. Returns null only when nothing is configured (no restriction).
        /// </summary>
        public static string? AllowedTenantId(IConfiguration configuration) =>
            FirstNonEmpty(
                configuration["AzureAd:AllowedTenantId"],
                Environment.GetEnvironmentVariable("M365_ALLOWED_TENANT_ID"),
                EntraSecretResolver.ResolveTenantId(configuration));

        /// <summary>
        /// Builds the Microsoft authorize URL for the authorization-code flow. Returns null
        /// when tenant/client are not configured (caller should surface "not configured").
        /// </summary>
        public static string? BuildAuthorizeUrl(IConfiguration configuration, string redirectUri, string state)
        {
            var tenant = EntraSecretResolver.ResolveTenantId(configuration);
            var client = EntraSecretResolver.ResolveClientId(configuration);
            if (string.IsNullOrWhiteSpace(tenant) || string.IsNullOrWhiteSpace(client))
                return null;

            return $"https://login.microsoftonline.com/{tenant}/oauth2/v2.0/authorize" +
                   $"?client_id={Uri.EscapeDataString(client!)}" +
                   "&response_type=code&response_mode=query" +
                   $"&redirect_uri={Uri.EscapeDataString(redirectUri)}" +
                   $"&scope={Uri.EscapeDataString("openid profile email User.Read")}" +
                   $"&state={Uri.EscapeDataString(state)}";
        }

        /// <summary>
        /// Exchanges the authorization code for tokens and returns the verified identity
        /// parsed from the id_token. Returns null on any failure (no throw), so the caller
        /// can fail closed to an "authentication failed" page.
        /// </summary>
        public static async Task<M365Identity?> ExchangeCodeAsync(
            IConfiguration configuration,
            HttpClient httpClient,
            string code,
            string redirectUri,
            CancellationToken cancellationToken = default)
        {
            var tenant = EntraSecretResolver.ResolveTenantId(configuration);
            var client = EntraSecretResolver.ResolveClientId(configuration);
            var secret = EntraSecretResolver.ResolveClientSecret(configuration);
            if (string.IsNullOrWhiteSpace(tenant) || string.IsNullOrWhiteSpace(client) || string.IsNullOrWhiteSpace(secret))
                return null;

            try
            {
                using var response = await httpClient.PostAsync(
                    $"https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token",
                    new FormUrlEncodedContent(new Dictionary<string, string>
                    {
                        ["client_id"] = client!,
                        ["client_secret"] = secret!,
                        ["code"] = code,
                        ["redirect_uri"] = redirectUri,
                        ["grant_type"] = "authorization_code",
                        ["scope"] = "openid profile email User.Read"
                    }),
                    cancellationToken).ConfigureAwait(false);

                var json = await response.Content.ReadAsStringAsync(cancellationToken).ConfigureAwait(false);
                if (!response.IsSuccessStatusCode)
                    return null;

                using var doc = JsonDocument.Parse(json);
                if (!doc.RootElement.TryGetProperty("id_token", out var idTokenEl))
                    return null;

                var claims = ParseIdTokenClaims(idTokenEl.GetString());
                var email = FirstNonEmpty(
                    Claim(claims, "preferred_username"),
                    Claim(claims, "email"),
                    Claim(claims, "upn"));
                var upn = FirstNonEmpty(Claim(claims, "upn"), Claim(claims, "preferred_username"), email);
                var name = FirstNonEmpty(Claim(claims, "name"), email) ?? string.Empty;
                var tid = Claim(claims, "tid") ?? string.Empty;

                if (string.IsNullOrWhiteSpace(email))
                    return null;

                return new M365Identity(email!, upn ?? email!, name, tid);
            }
            catch
            {
                return null;
            }
        }

        /// <summary>
        /// Restricts sign-in to the configured tenant. Returns true when the caller should
        /// allow the identity, false when it must be rejected (tenant mismatch).
        /// </summary>
        public static bool IsTenantAllowed(IConfiguration configuration, M365Identity identity)
        {
            var allowed = AllowedTenantId(configuration);
            if (string.IsNullOrWhiteSpace(allowed))
                return true; // no restriction configured
            return string.Equals(allowed, identity.TenantId, StringComparison.OrdinalIgnoreCase);
        }

        /// <summary>
        /// Mints the standard KoreNet session JWT (HMAC-SHA256, issuer/audience from
        /// JwtValidation config, key from Key Vault / env) — identical shape to the
        /// password-login session token so the existing cookie / bearer pipeline accepts it.
        /// </summary>
        public static string MintSessionJwt(IConfiguration configuration, string userId, string email, string? roles = null)
        {
            var options = new JwtValidationOptions();
            configuration.GetSection("JwtValidation").Bind(options);

            var secret = JwtValidationOptions.ResolveSecret(options);
            var keyBytes = JwtValidationOptions.GetKeyBytes(secret);
            var signingKey = new SymmetricSecurityKey(keyBytes)
            {
                KeyId = JwtValidationOptions.DeriveKeyId(keyBytes)
            };
            var credentials = new SigningCredentials(signingKey, SecurityAlgorithms.HmacSha256);

            var issuer = FirstNonEmpty(
                configuration["JwtValidation:Issuer"], configuration["JWT:Issuer"]) ?? "korenet.cloud";
            var audience = FirstNonEmpty(
                configuration["JwtValidation:Audience"], configuration["JWT:Audience"]) ?? "api.korenet.cloud";

            var now = DateTime.UtcNow;
            var token = new JwtSecurityToken(
                issuer: issuer,
                audience: audience,
                claims: new[]
                {
                    new Claim("sub", userId),
                    new Claim("email", email),
                    new Claim(ClaimTypes.Email, email),
                    new Claim("preferred_username", email),
                    new Claim("purpose", "session"),
                    new Claim("auth_method", "m365"),
                    new Claim("auth_time", DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString()),
                    new Claim("mfa_verified", "true"),
                    new Claim("roles", roles ?? DefaultSessionRoles)
                },
                notBefore: now,
                expires: now.AddDays(7),
                signingCredentials: credentials);

            return new JwtSecurityTokenHandler().WriteToken(token);
        }

        /// <summary>
        /// Validates that a return URL is a safe redirect target (an allow-listed KoreNet
        /// host or a same-origin relative path). Returns the fallback when unsafe.
        /// </summary>
        public static string SafeReturnUrl(string? returnUrl, string fallback)
        {
            if (string.IsNullOrWhiteSpace(returnUrl))
                return fallback;

            // Relative same-origin path (e.g. "/portal.html").
            if (returnUrl.StartsWith('/') && !returnUrl.StartsWith("//"))
                return returnUrl;

            if (Uri.TryCreate(returnUrl, UriKind.Absolute, out var uri) &&
                (uri.Scheme == Uri.UriSchemeHttps || uri.Scheme == Uri.UriSchemeHttp))
            {
                var host = uri.Host;
                var allowed = host.Equals("korenet.vip", StringComparison.OrdinalIgnoreCase)
                              || host.EndsWith(".korenet.vip", StringComparison.OrdinalIgnoreCase)
                              || host.Equals("korenet.cloud", StringComparison.OrdinalIgnoreCase)
                              || host.EndsWith(".korenet.cloud", StringComparison.OrdinalIgnoreCase)
                              || host.Equals("localhost", StringComparison.OrdinalIgnoreCase)
                              || host.Equals("127.0.0.1", StringComparison.Ordinal);
                if (allowed)
                    return returnUrl;
            }

            return fallback;
        }

        private static List<Claim> ParseIdTokenClaims(string? idToken)
        {
            var claims = new List<Claim>();
            if (string.IsNullOrWhiteSpace(idToken))
                return claims;

            var parts = idToken!.Split('.');
            if (parts.Length < 2)
                return claims;

            var payload = parts[1].Replace('-', '+').Replace('_', '/');
            switch (payload.Length % 4) { case 2: payload += "=="; break; case 3: payload += "="; break; }

            var bytes = Convert.FromBase64String(payload);
            using var doc = JsonDocument.Parse(bytes);
            foreach (var prop in doc.RootElement.EnumerateObject())
            {
                var value = prop.Value.ValueKind == JsonValueKind.String
                    ? prop.Value.GetString() ?? string.Empty
                    : prop.Value.ToString();
                claims.Add(new Claim(prop.Name, value));
            }
            return claims;
        }

        private static string? Claim(List<Claim> claims, string type)
        {
            foreach (var c in claims)
                if (string.Equals(c.Type, type, StringComparison.OrdinalIgnoreCase))
                    return c.Value;
            return null;
        }

        private static string? FirstNonEmpty(params string?[] values)
        {
            foreach (var v in values)
                if (!string.IsNullOrWhiteSpace(v))
                    return v!.Trim();
            return null;
        }
    }
}
