using System.Security.Claims;
using System.Text.Json;
using Common.Fabric.Configuration;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authentication.Cookies;

namespace One.KoreNet.Module.Auth;

/// <summary>
/// Self-contained Microsoft 365 (Entra ID) SSO for the ONE.KoreNet dashboard.
/// OAuth2 authorization-code flow against login.microsoftonline.com, reusing the
/// platform's canonical <see cref="EntraSecretResolver"/> credential resolution
/// (AzureAd:*, MicrosoftGraph:*, GRAPH_* / M365_* / AZURE_AD_* env, Key Vault
/// MicrosoftGraph-*). On success a signed cookie principal is issued.
/// Non-breaking: if Entra credentials are not configured, /auth/login returns 503
/// and the dashboard remains reachable.
/// </summary>
public static class M365SsoEndpoints
{
    public const string Scheme = "M365Cookie";

    public static IServiceCollection AddM365Sso(this IServiceCollection services)
    {
        services.AddAuthentication().AddCookie(Scheme, o =>
        {
            o.Cookie.Name = "one_korenet_m365";
            o.Cookie.HttpOnly = true;
            o.Cookie.SameSite = SameSiteMode.Lax;
            o.Cookie.SecurePolicy = CookieSecurePolicy.Always;
            // Optional shared-domain session (e.g. ".korenet.cloud") so the
            // ONE.* / unified.* hosts share one sign-in. Unset = host-bound.
            var domain = Environment.GetEnvironmentVariable("ONE_M365_COOKIE_DOMAIN");
            if (!string.IsNullOrWhiteSpace(domain)) o.Cookie.Domain = domain;
            o.ExpireTimeSpan = TimeSpan.FromHours(8);
            o.SlidingExpiration = true;
        });
        return services;
    }

    private static bool GateEnabled() =>
        string.Equals(Environment.GetEnvironmentVariable("ONE_M365_REQUIRED"), "true", StringComparison.OrdinalIgnoreCase);

    public static void MapM365Sso(this WebApplication app)
    {
        var group = app.MapGroup("/auth");

        // Kick off Microsoft sign-in.
        group.MapGet("/login", (HttpContext ctx, IConfiguration cfg, string? returnUrl) =>
        {
            var tenant = EntraSecretResolver.ResolveTenantId(cfg);
            var client = EntraSecretResolver.ResolveClientId(cfg);
            if (string.IsNullOrWhiteSpace(tenant) || string.IsNullOrWhiteSpace(client))
            {
                return Results.Json(new
                {
                    error = "m365_not_configured",
                    detail = "Set AZURE_AD_TENANT_ID / AZURE_AD_CLIENT_ID / AZURE_AD_CLIENT_SECRET (or MicrosoftGraph-* Key Vault secrets) on the deployment."
                }, statusCode: 503);
            }

            var redirectUri = ResolveRedirectUri(ctx, cfg);
            var state = Uri.EscapeDataString(SafeReturn(returnUrl));
            var url = $"https://login.microsoftonline.com/{tenant}/oauth2/v2.0/authorize" +
                      $"?client_id={Uri.EscapeDataString(client!)}" +
                      "&response_type=code&response_mode=query" +
                      $"&redirect_uri={Uri.EscapeDataString(redirectUri)}" +
                      $"&scope={Uri.EscapeDataString("openid profile email User.Read")}" +
                      $"&state={state}";
            return Results.Redirect(url);
        });

        // Microsoft redirects back here with an authorization code.
        group.MapGet("/callback", async (HttpContext ctx, IConfiguration cfg, IHttpClientFactory httpFactory,
            string? code, string? state, string? error, string? error_description) =>
        {
            if (!string.IsNullOrEmpty(error))
                return Results.Content($"<h3>M365 sign-in failed</h3><p>{System.Net.WebUtility.HtmlEncode(error)}: {System.Net.WebUtility.HtmlEncode(error_description)}</p><a href=\"/\">back</a>", "text/html");
            if (string.IsNullOrWhiteSpace(code))
                return Results.BadRequest(new { error = "missing_code" });

            var tenant = EntraSecretResolver.ResolveTenantId(cfg);
            var client = EntraSecretResolver.ResolveClientId(cfg);
            var secret = EntraSecretResolver.ResolveClientSecret(cfg);
            if (string.IsNullOrWhiteSpace(tenant) || string.IsNullOrWhiteSpace(client) || string.IsNullOrWhiteSpace(secret))
                return Results.Json(new { error = "m365_not_configured" }, statusCode: 503);

            var redirectUri = ResolveRedirectUri(ctx, cfg);
            var http = httpFactory.CreateClient();
            var form = new Dictionary<string, string>
            {
                ["client_id"] = client!,
                ["client_secret"] = secret!,
                ["code"] = code!,
                ["redirect_uri"] = redirectUri,
                ["grant_type"] = "authorization_code",
                ["scope"] = "openid profile email User.Read"
            };

            using var resp = await http.PostAsync(
                $"https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token",
                new FormUrlEncodedContent(form));
            var json = await resp.Content.ReadAsStringAsync();
            if (!resp.IsSuccessStatusCode)
                return Results.Content($"<h3>M365 token exchange failed</h3><pre>{System.Net.WebUtility.HtmlEncode(json)}</pre><a href=\"/auth/login\">retry</a>", "text/html");

            using var doc = JsonDocument.Parse(json);
            if (!doc.RootElement.TryGetProperty("id_token", out var idTokenEl))
                return Results.Content("<h3>M365 sign-in failed</h3><p>No id_token returned.</p>", "text/html");

            var claims = ParseIdToken(idTokenEl.GetString()!);
            var identity = new ClaimsIdentity(claims, Scheme, "name", ClaimTypes.Role);
            await ctx.SignInAsync(Scheme, new ClaimsPrincipal(identity),
                new AuthenticationProperties { IsPersistent = true });

            return Results.Redirect(SafeReturn(state));
        });

        group.MapGet("/logout", async (HttpContext ctx) =>
        {
            await ctx.SignOutAsync(Scheme);
            return Results.Redirect("/");
        });

        // Current sign-in state (consumed by the dashboard header).
        group.MapGet("/me", async (HttpContext ctx) =>
        {
            var result = await ctx.AuthenticateAsync(Scheme);
            var p = result.Principal;
            var authed = result.Succeeded && p?.Identity?.IsAuthenticated == true;
            return Results.Json(new
            {
                authenticated = authed,
                gate = GateEnabled(),
                name = p?.FindFirst("name")?.Value,
                email = p?.FindFirst("preferred_username")?.Value ?? p?.FindFirst("email")?.Value
            });
        });
    }

    /// <summary>
    /// Optional hard gate — only active when ONE_M365_REQUIRED=true. Redirects
    /// unauthenticated browser requests for the dashboard to /auth/login.
    /// </summary>
    public static void UseM365Gate(this WebApplication app)
    {
        app.Use(async (ctx, next) =>
        {
            if (!GateEnabled()) { await next(); return; }

            var path = ctx.Request.Path.Value ?? "/";
            var isProtected = path == "/" || path.StartsWith("/api/dashboard", StringComparison.OrdinalIgnoreCase);
            var isOpen = path.StartsWith("/auth", StringComparison.OrdinalIgnoreCase)
                         || path.StartsWith("/health", StringComparison.OrdinalIgnoreCase)
                         || path.StartsWith("/sovereign-tier", StringComparison.OrdinalIgnoreCase);

            if (isProtected && !isOpen)
            {
                var result = await ctx.AuthenticateAsync(Scheme);
                if (!result.Succeeded)
                {
                    ctx.Response.Redirect($"/auth/login?returnUrl={Uri.EscapeDataString(path)}");
                    return;
                }
            }
            await next();
        });
    }

    private static string ResolveRedirectUri(HttpContext ctx, IConfiguration cfg)
    {
        var configured = cfg["AzureAd:RedirectUri"] ?? Environment.GetEnvironmentVariable("ONE_M365_REDIRECT_URI");
        if (!string.IsNullOrWhiteSpace(configured)) return configured!;
        // Honour the external host/proto (behind nginx ingress terminating TLS).
        var proto = ctx.Request.Headers["X-Forwarded-Proto"].FirstOrDefault() ?? ctx.Request.Scheme;
        var host = ctx.Request.Headers["X-Forwarded-Host"].FirstOrDefault() ?? ctx.Request.Host.Value;
        return $"{proto}://{host}/auth/callback";
    }

    private static string SafeReturn(string? url) =>
        !string.IsNullOrWhiteSpace(url) && url.StartsWith('/') && !url.StartsWith("//") ? url : "/";

    private static List<Claim> ParseIdToken(string idToken)
    {
        var claims = new List<Claim>();
        var parts = idToken.Split('.');
        if (parts.Length < 2) return claims;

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
}
