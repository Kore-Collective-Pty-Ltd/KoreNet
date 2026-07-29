<<<<<<< HEAD
using System.IdentityModel.Tokens.Jwt;
using System.Net.Http.Headers;
using System.Security.Claims;
using System.Text.Json;
using Common.Fabric.Auth;
using Common.Fabric.Configuration;
using KoreIdBankSettlement.Module.Config;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authentication.Cookies;
using Microsoft.Extensions.Configuration;
using Microsoft.IdentityModel.Tokens;

namespace KoreIdBankSettlement.Module.Security;

public static class M365SsoEndpoints
{
    public const string Scheme = "M365Cookie";
    private const string FleetJwtTokenName = "fleet_jwt";

    public static IServiceCollection AddM365Sso(this IServiceCollection services)
    {
        services.AddAuthentication().AddCookie(Scheme, options =>
        {
            options.Cookie.Name = "kore_force_settlement_m365";
            options.Cookie.HttpOnly = true;
            options.Cookie.SameSite = SameSiteMode.Lax;
            options.Cookie.SecurePolicy = CookieSecurePolicy.Always;
            options.ExpireTimeSpan = TimeSpan.FromHours(8);
            options.SlidingExpiration = true;
            options.Events.OnRedirectToLogin = context =>
            {
                context.Response.StatusCode = StatusCodes.Status401Unauthorized;
                return Task.CompletedTask;
            };
        });
        return services;
    }

    public static void MapM365Sso(this WebApplication app, ModuleConfig moduleConfig)
    {
        var group = app.MapGroup("/auth");

        group.MapGet("/login", (HttpContext context, IConfiguration configuration, string? returnUrl) =>
        {
            var tenantId = EntraSecretResolver.ResolveTenantId(configuration);
            var clientId = EntraSecretResolver.ResolveClientId(configuration);
            if (string.IsNullOrWhiteSpace(tenantId) || string.IsNullOrWhiteSpace(clientId))
                return Results.Json(new { error = "m365_not_configured" }, statusCode: StatusCodes.Status503ServiceUnavailable);

            var redirectUri = ResolveRedirectUri(context, configuration);
            var state = Uri.EscapeDataString(SafeReturn(returnUrl));
            var authorizeUrl = $"https://login.microsoftonline.com/{tenantId}/oauth2/v2.0/authorize" +
                               $"?client_id={Uri.EscapeDataString(clientId)}" +
                               "&response_type=code&response_mode=query" +
                               $"&redirect_uri={Uri.EscapeDataString(redirectUri)}" +
                               $"&scope={Uri.EscapeDataString("openid profile email User.Read")}" +
                               $"&state={state}";
            return Results.Redirect(authorizeUrl);
        });

        group.MapGet("/callback", async (
            HttpContext context,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory,
            string? code,
            string? state,
            string? error,
            CancellationToken cancellationToken) =>
        {
            if (!string.IsNullOrWhiteSpace(error) || string.IsNullOrWhiteSpace(code))
                return Results.Json(new { error = "m365_sign_in_failed" }, statusCode: StatusCodes.Status401Unauthorized);

            var tenantId = EntraSecretResolver.ResolveTenantId(configuration);
            var clientId = EntraSecretResolver.ResolveClientId(configuration);
            var clientSecret = EntraSecretResolver.ResolveClientSecret(configuration);
            if (string.IsNullOrWhiteSpace(tenantId) || string.IsNullOrWhiteSpace(clientId) || string.IsNullOrWhiteSpace(clientSecret))
                return Results.Json(new { error = "m365_not_configured" }, statusCode: StatusCodes.Status503ServiceUnavailable);

            var redirectUri = ResolveRedirectUri(context, configuration);
            var client = httpClientFactory.CreateClient("m365-sso");
            using var tokenResponse = await client.PostAsync(
                $"https://login.microsoftonline.com/{tenantId}/oauth2/v2.0/token",
                new FormUrlEncodedContent(new Dictionary<string, string>
                {
                    ["client_id"] = clientId,
                    ["client_secret"] = clientSecret,
                    ["code"] = code,
                    ["redirect_uri"] = redirectUri,
                    ["grant_type"] = "authorization_code",
                    ["scope"] = "openid profile email User.Read"
                }),
                cancellationToken);
            if (!tokenResponse.IsSuccessStatusCode)
                return Results.Json(new { error = "m365_token_exchange_failed" }, statusCode: StatusCodes.Status401Unauthorized);

            using var tokenDocument = JsonDocument.Parse(await tokenResponse.Content.ReadAsStringAsync(cancellationToken));
            if (!tokenDocument.RootElement.TryGetProperty("access_token", out var accessTokenElement))
                return Results.Json(new { error = "m365_access_token_missing" }, statusCode: StatusCodes.Status401Unauthorized);
            var accessToken = accessTokenElement.GetString();
            if (string.IsNullOrWhiteSpace(accessToken)) return Results.Unauthorized();

            using var graphRequest = new HttpRequestMessage(HttpMethod.Get, "https://graph.microsoft.com/v1.0/me?$select=id,userPrincipalName,mail");
            graphRequest.Headers.Authorization = new AuthenticationHeaderValue("Bearer", accessToken);
            using var graphResponse = await client.SendAsync(graphRequest, cancellationToken);
            if (!graphResponse.IsSuccessStatusCode) return Results.Unauthorized();
            using var graphDocument = JsonDocument.Parse(await graphResponse.Content.ReadAsStringAsync(cancellationToken));
            var upn = graphDocument.RootElement.TryGetProperty("userPrincipalName", out var upnElement)
                ? upnElement.GetString()
                : null;
            if (!string.Equals(upn, moduleConfig.AllowedUser, StringComparison.OrdinalIgnoreCase))
                return Results.Json(new { error = "m365_user_not_authorized" }, statusCode: StatusCodes.Status403Forbidden);

            // Mint the KoreNet (fleet) JWT locally with the shared HMAC-SHA256 signing
            // secret (the same key the downstream settlement backend validates). This
            // replaces the fragile external credential-broker hop that was dead-ending
            // login. Minting is BEST-EFFORT: a single settlement page must still render
            // after a verified M365 sign-in even if the signing secret is momentarily
            // unavailable. If the JWT can't be minted, the landing page and login still
            // work; only settlement POSTs (which require the JWT) stay gated until it is
            // present. Login therefore never dead-ends on a JSON error page again.
            var fleetJwt = MintFleetJwt(configuration, moduleConfig.AllowedUser);

            var claims = new[]
            {
                new Claim("preferred_username", moduleConfig.AllowedUser),
                new Claim(ClaimTypes.Name, moduleConfig.AllowedUser)
            };
            var properties = new AuthenticationProperties { IsPersistent = true };
            properties.StoreTokens(new[]
            {
                new AuthenticationToken { Name = FleetJwtTokenName, Value = fleetJwt }
            });
            await context.SignInAsync(Scheme, new ClaimsPrincipal(new ClaimsIdentity(claims, Scheme)), properties);
            return Results.Redirect(SafeReturn(state));
        });

        group.MapGet("/me", async (HttpContext context) =>
        {
            var result = await context.AuthenticateAsync(Scheme);
            var email = result.Principal?.FindFirstValue("preferred_username");
            return Results.Json(new
            {
                authenticated = result.Succeeded && string.Equals(email, moduleConfig.AllowedUser, StringComparison.OrdinalIgnoreCase),
                email
            });
        });

        group.MapGet("/logout", async (HttpContext context) =>
        {
            await context.SignOutAsync(Scheme);
            return Results.Redirect("/");
        });
    }

    public static async Task<string?> GetFleetJwtAsync(HttpContext context) =>
        await context.GetTokenAsync(Scheme, FleetJwtTokenName);

    /// <summary>
    /// Mints a KoreNet (fleet) JWT locally using the shared HMAC-SHA256 signing secret,
    /// mirroring how the platform (korenet-api) signs/validates: issuer korenet.cloud,
    /// audience korenet-sovereign, secret from KORENET_JWT_SECRET. Best-effort: returns
    /// null (never throws) when no signing secret is configured, so login still completes
    /// and the landing page renders. Public so the request pipeline can mint per-request
    /// (the BFF pattern) rather than depend on a token stored in the cookie.
    /// </summary>
    public static string? MintFleetJwt(IConfiguration configuration, string subject)
    {
        try
        {
            var issuer = FirstConfigured(
                Environment.GetEnvironmentVariable("JWT__Issuer"),
                configuration["JwtValidation:Issuer"],
                configuration["JWT:Issuer"]) ?? "korenet.cloud";
            var audience = FirstConfigured(
                Environment.GetEnvironmentVariable("JWT__Audience"),
                configuration["JwtValidation:Audience"],
                configuration["JWT:Audience"]) ?? "korenet-sovereign";
            var secret = FirstConfigured(
                Environment.GetEnvironmentVariable("KORENET_JWT_SECRET"),
                Environment.GetEnvironmentVariable("JWT__SecretKey"),
                configuration["JwtValidation:SecretKey"],
                configuration["JWT:SecretKey"],
                configuration["JWT-SECRET-KEY"],
                configuration["KORENET_JWT_SECRET"]);
            if (string.IsNullOrWhiteSpace(secret))
                return null;

            var keyBytes = JwtValidationOptions.GetKeyBytes(secret);
            var signingKey = new SymmetricSecurityKey(keyBytes) { KeyId = JwtValidationOptions.DeriveKeyId(keyBytes) };
            var credentials = new SigningCredentials(signingKey, SecurityAlgorithms.HmacSha256);

            var now = DateTime.UtcNow;
            var claims = new[]
            {
                new Claim(JwtRegisteredClaimNames.Sub, subject),
                new Claim(JwtRegisteredClaimNames.Jti, Guid.NewGuid().ToString()),
                new Claim("preferred_username", subject),
                new Claim("upn", subject),
                new Claim("role", "settlement-operator"),
                new Claim("scope", "settlement.force")
            };

            var token = new JwtSecurityToken(
                issuer: issuer,
                audience: audience,
                claims: claims,
                notBefore: now,
                expires: now.AddHours(8),
                signingCredentials: credentials);

            return new JwtSecurityTokenHandler().WriteToken(token);
        }
        catch
        {
            return null;
        }
    }

    private static string? FirstConfigured(params string?[] values)
    {
        foreach (var v in values)
            if (!string.IsNullOrWhiteSpace(v)) return v.Trim();
        return null;
    }

    private static string ResolveRedirectUri(HttpContext context, IConfiguration configuration) =>
        configuration["KoreIdSettlement:M365RedirectUri"]
        ?? "https://forcesettlement.korenet.cloud/auth/callback";

    private static string SafeReturn(string? value) =>
        !string.IsNullOrWhiteSpace(value) && value.StartsWith('/') && !value.StartsWith("//", StringComparison.Ordinal)
            ? value
            : "/";
}
=======
using System.IdentityModel.Tokens.Jwt;
using System.Net.Http.Headers;
using System.Security.Claims;
using System.Text.Json;
using Common.Fabric.Auth;
using Common.Fabric.Configuration;
using KoreIdBankSettlement.Module.Config;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authentication.Cookies;
using Microsoft.Extensions.Configuration;
using Microsoft.IdentityModel.Tokens;

namespace KoreIdBankSettlement.Module.Security;

public static class M365SsoEndpoints
{
    public const string Scheme = "M365Cookie";
    private const string FleetJwtTokenName = "fleet_jwt";

    public static IServiceCollection AddM365Sso(this IServiceCollection services)
    {
        services.AddAuthentication().AddCookie(Scheme, options =>
        {
            options.Cookie.Name = "kore_force_settlement_m365";
            options.Cookie.HttpOnly = true;
            options.Cookie.SameSite = SameSiteMode.Lax;
            options.Cookie.SecurePolicy = CookieSecurePolicy.Always;
            options.ExpireTimeSpan = TimeSpan.FromHours(8);
            options.SlidingExpiration = true;
            options.Events.OnRedirectToLogin = context =>
            {
                context.Response.StatusCode = StatusCodes.Status401Unauthorized;
                return Task.CompletedTask;
            };
        });
        return services;
    }

    public static void MapM365Sso(this WebApplication app, ModuleConfig moduleConfig)
    {
        var group = app.MapGroup("/auth");

        group.MapGet("/login", (HttpContext context, IConfiguration configuration, string? returnUrl) =>
        {
            var tenantId = EntraSecretResolver.ResolveTenantId(configuration);
            var clientId = EntraSecretResolver.ResolveClientId(configuration);
            if (string.IsNullOrWhiteSpace(tenantId) || string.IsNullOrWhiteSpace(clientId))
                return Results.Json(new { error = "m365_not_configured" }, statusCode: StatusCodes.Status503ServiceUnavailable);

            var redirectUri = ResolveRedirectUri(context, configuration);
            var state = Uri.EscapeDataString(SafeReturn(returnUrl));
            var authorizeUrl = $"https://login.microsoftonline.com/{tenantId}/oauth2/v2.0/authorize" +
                               $"?client_id={Uri.EscapeDataString(clientId)}" +
                               "&response_type=code&response_mode=query" +
                               $"&redirect_uri={Uri.EscapeDataString(redirectUri)}" +
                               $"&scope={Uri.EscapeDataString("openid profile email User.Read")}" +
                               $"&state={state}";
            return Results.Redirect(authorizeUrl);
        });

        group.MapGet("/callback", async (
            HttpContext context,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory,
            string? code,
            string? state,
            string? error,
            CancellationToken cancellationToken) =>
        {
            if (!string.IsNullOrWhiteSpace(error) || string.IsNullOrWhiteSpace(code))
                return Results.Json(new { error = "m365_sign_in_failed" }, statusCode: StatusCodes.Status401Unauthorized);

            var tenantId = EntraSecretResolver.ResolveTenantId(configuration);
            var clientId = EntraSecretResolver.ResolveClientId(configuration);
            var clientSecret = EntraSecretResolver.ResolveClientSecret(configuration);
            if (string.IsNullOrWhiteSpace(tenantId) || string.IsNullOrWhiteSpace(clientId) || string.IsNullOrWhiteSpace(clientSecret))
                return Results.Json(new { error = "m365_not_configured" }, statusCode: StatusCodes.Status503ServiceUnavailable);

            var redirectUri = ResolveRedirectUri(context, configuration);
            var client = httpClientFactory.CreateClient("m365-sso");
            using var tokenResponse = await client.PostAsync(
                $"https://login.microsoftonline.com/{tenantId}/oauth2/v2.0/token",
                new FormUrlEncodedContent(new Dictionary<string, string>
                {
                    ["client_id"] = clientId,
                    ["client_secret"] = clientSecret,
                    ["code"] = code,
                    ["redirect_uri"] = redirectUri,
                    ["grant_type"] = "authorization_code",
                    ["scope"] = "openid profile email User.Read"
                }),
                cancellationToken);
            if (!tokenResponse.IsSuccessStatusCode)
                return Results.Json(new { error = "m365_token_exchange_failed" }, statusCode: StatusCodes.Status401Unauthorized);

            using var tokenDocument = JsonDocument.Parse(await tokenResponse.Content.ReadAsStringAsync(cancellationToken));
            if (!tokenDocument.RootElement.TryGetProperty("access_token", out var accessTokenElement))
                return Results.Json(new { error = "m365_access_token_missing" }, statusCode: StatusCodes.Status401Unauthorized);
            var accessToken = accessTokenElement.GetString();
            if (string.IsNullOrWhiteSpace(accessToken)) return Results.Unauthorized();

            using var graphRequest = new HttpRequestMessage(HttpMethod.Get, "https://graph.microsoft.com/v1.0/me?$select=id,userPrincipalName,mail");
            graphRequest.Headers.Authorization = new AuthenticationHeaderValue("Bearer", accessToken);
            using var graphResponse = await client.SendAsync(graphRequest, cancellationToken);
            if (!graphResponse.IsSuccessStatusCode) return Results.Unauthorized();
            using var graphDocument = JsonDocument.Parse(await graphResponse.Content.ReadAsStringAsync(cancellationToken));
            var upn = graphDocument.RootElement.TryGetProperty("userPrincipalName", out var upnElement)
                ? upnElement.GetString()
                : null;
            if (!string.Equals(upn, moduleConfig.AllowedUser, StringComparison.OrdinalIgnoreCase))
                return Results.Json(new { error = "m365_user_not_authorized" }, statusCode: StatusCodes.Status403Forbidden);

            // Mint the KoreNet (fleet) JWT locally with the shared HMAC-SHA256 signing
            // secret (the same key the downstream settlement backend validates). This
            // replaces the fragile external credential-broker hop that was dead-ending
            // login. Minting is BEST-EFFORT: a single settlement page must still render
            // after a verified M365 sign-in even if the signing secret is momentarily
            // unavailable. If the JWT can't be minted, the landing page and login still
            // work; only settlement POSTs (which require the JWT) stay gated until it is
            // present. Login therefore never dead-ends on a JSON error page again.
            var fleetJwt = MintFleetJwt(configuration, moduleConfig.AllowedUser);

            var claims = new[]
            {
                new Claim("preferred_username", moduleConfig.AllowedUser),
                new Claim(ClaimTypes.Name, moduleConfig.AllowedUser)
            };
            var properties = new AuthenticationProperties { IsPersistent = true };
            properties.StoreTokens(new[]
            {
                new AuthenticationToken { Name = FleetJwtTokenName, Value = fleetJwt }
            });
            await context.SignInAsync(Scheme, new ClaimsPrincipal(new ClaimsIdentity(claims, Scheme)), properties);
            return Results.Redirect(SafeReturn(state));
        });

        group.MapGet("/me", async (HttpContext context) =>
        {
            var result = await context.AuthenticateAsync(Scheme);
            var email = result.Principal?.FindFirstValue("preferred_username");
            return Results.Json(new
            {
                authenticated = result.Succeeded && string.Equals(email, moduleConfig.AllowedUser, StringComparison.OrdinalIgnoreCase),
                email
            });
        });

        group.MapGet("/logout", async (HttpContext context) =>
        {
            await context.SignOutAsync(Scheme);
            return Results.Redirect("/");
        });
    }

    public static async Task<string?> GetFleetJwtAsync(HttpContext context) =>
        await context.GetTokenAsync(Scheme, FleetJwtTokenName);

    /// <summary>
    /// Mints a KoreNet (fleet) JWT locally using the shared HMAC-SHA256 signing secret,
    /// mirroring how the platform (korenet-api) signs/validates: issuer korenet.cloud,
    /// audience korenet-sovereign, secret from KORENET_JWT_SECRET. Best-effort: returns
    /// null (never throws) when no signing secret is configured, so login still completes
    /// and the landing page renders. Public so the request pipeline can mint per-request
    /// (the BFF pattern) rather than depend on a token stored in the cookie.
    /// </summary>
    public static string? MintFleetJwt(IConfiguration configuration, string subject)
    {
        try
        {
            var issuer = FirstConfigured(
                Environment.GetEnvironmentVariable("JWT__Issuer"),
                configuration["JwtValidation:Issuer"],
                configuration["JWT:Issuer"]) ?? "korenet.cloud";
            var audience = FirstConfigured(
                Environment.GetEnvironmentVariable("JWT__Audience"),
                configuration["JwtValidation:Audience"],
                configuration["JWT:Audience"]) ?? "korenet-sovereign";
            var secret = FirstConfigured(
                Environment.GetEnvironmentVariable("KORENET_JWT_SECRET"),
                Environment.GetEnvironmentVariable("JWT__SecretKey"),
                configuration["JwtValidation:SecretKey"],
                configuration["JWT:SecretKey"],
                configuration["JWT-SECRET-KEY"],
                configuration["KORENET_JWT_SECRET"]);
            if (string.IsNullOrWhiteSpace(secret))
                return null;

            var keyBytes = JwtValidationOptions.GetKeyBytes(secret);
            var signingKey = new SymmetricSecurityKey(keyBytes) { KeyId = JwtValidationOptions.DeriveKeyId(keyBytes) };
            var credentials = new SigningCredentials(signingKey, SecurityAlgorithms.HmacSha256);

            var now = DateTime.UtcNow;
            var claims = new[]
            {
                new Claim(JwtRegisteredClaimNames.Sub, subject),
                new Claim(JwtRegisteredClaimNames.Jti, Guid.NewGuid().ToString()),
                new Claim("preferred_username", subject),
                new Claim("upn", subject),
                new Claim("role", "settlement-operator"),
                new Claim("scope", "settlement.force")
            };

            var token = new JwtSecurityToken(
                issuer: issuer,
                audience: audience,
                claims: claims,
                notBefore: now,
                expires: now.AddHours(8),
                signingCredentials: credentials);

            return new JwtSecurityTokenHandler().WriteToken(token);
        }
        catch
        {
            return null;
        }
    }

    private static string? FirstConfigured(params string?[] values)
    {
        foreach (var v in values)
            if (!string.IsNullOrWhiteSpace(v)) return v.Trim();
        return null;
    }

    private static string ResolveRedirectUri(HttpContext context, IConfiguration configuration) =>
        configuration["KoreIdSettlement:M365RedirectUri"]
        ?? "https://forcesettlement.korenet.cloud/auth/callback";

    private static string SafeReturn(string? value) =>
        !string.IsNullOrWhiteSpace(value) && value.StartsWith('/') && !value.StartsWith("//", StringComparison.Ordinal)
            ? value
            : "/";
}
>>>>>>> origin/main
