using System.Net.Http.Headers;
using System.Security.Claims;
using System.Text.Json;
using Common.Fabric.Configuration;
using KoreIdBankSettlement.Module.Config;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authentication.Cookies;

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

            using var brokerRequest = new HttpRequestMessage(HttpMethod.Post, moduleConfig.CredentialBrokerUrl);
            brokerRequest.Headers.Authorization = new AuthenticationHeaderValue("Bearer", accessToken);
            brokerRequest.Content = JsonContent.Create(new { upn, tenantId });
            using var brokerResponse = await client.SendAsync(brokerRequest, cancellationToken);
            if (!brokerResponse.IsSuccessStatusCode)
                return Results.Json(new { error = "fleet_credential_exchange_failed" }, statusCode: StatusCodes.Status502BadGateway);
            using var brokerDocument = JsonDocument.Parse(await brokerResponse.Content.ReadAsStringAsync(cancellationToken));
            if (!brokerDocument.RootElement.TryGetProperty("jwt", out var fleetJwtElement) || string.IsNullOrWhiteSpace(fleetJwtElement.GetString()))
                return Results.Json(new { error = "fleet_jwt_missing" }, statusCode: StatusCodes.Status502BadGateway);
            if (!brokerDocument.RootElement.TryGetProperty("upn", out var brokerUpn) ||
                !string.Equals(brokerUpn.GetString(), moduleConfig.AllowedUser, StringComparison.OrdinalIgnoreCase))
                return Results.Json(new { error = "broker_identity_mismatch" }, statusCode: StatusCodes.Status403Forbidden);

            var claims = new[]
            {
                new Claim("preferred_username", moduleConfig.AllowedUser),
                new Claim(ClaimTypes.Name, moduleConfig.AllowedUser)
            };
            var properties = new AuthenticationProperties { IsPersistent = true };
            properties.StoreTokens(new[]
            {
                new AuthenticationToken { Name = FleetJwtTokenName, Value = fleetJwtElement.GetString() }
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

    private static string ResolveRedirectUri(HttpContext context, IConfiguration configuration) =>
        configuration["KoreIdSettlement:M365RedirectUri"]
        ?? "https://forcesettlement.korenet.cloud/auth/callback";

    private static string SafeReturn(string? value) =>
        !string.IsNullOrWhiteSpace(value) && value.StartsWith('/') && !value.StartsWith("//", StringComparison.Ordinal)
            ? value
            : "/";
}
