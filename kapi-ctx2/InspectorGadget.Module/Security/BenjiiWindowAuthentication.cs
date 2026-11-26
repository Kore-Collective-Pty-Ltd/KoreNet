using System.Security.Claims;
using System.Text.Json;
using Common.Fabric.Messaging;
using Common.Fabric.Security;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;

namespace InspectorGadget.Module.Security;

public static class BenjiiWindowAuthentication
{
    public const string Scheme = "BenjiiWindowUser";

    public static IServiceCollection AddBenjiiWindowAuthentication(this IServiceCollection services, IConfiguration configuration)
    {
        var tenant = configuration["Benjii:BrowserAuthentication:TenantId"];
        var audience = configuration["Benjii:BrowserAuthentication:Audience"];
        services.AddAuthentication().AddJwtBearer(Scheme, options =>
        {
            options.MapInboundClaims = false;
            options.RequireHttpsMetadata = true;
            if (Guid.TryParse(tenant, out _)) options.Authority = $"https://login.microsoftonline.com/{tenant}/v2.0";
            options.TokenValidationParameters = new TokenValidationParameters
            {
                ValidateIssuer = true, ValidateAudience = true, ValidAudience = audience,
                ValidateLifetime = true, RequireExpirationTime = true,
                RequireSignedTokens = true, ValidateIssuerSigningKey = true,
                RoleClaimType = "roles", NameClaimType = "oid", ClockSkew = TimeSpan.FromMinutes(1)
            };
        });
        return services;
    }
}

public sealed class BenjiiWindowAuthenticationMiddleware(RequestDelegate next, ILogger<BenjiiWindowAuthenticationMiddleware> logger)
{
    public async Task InvokeAsync(HttpContext context, IConfiguration configuration, Microsoft.AspNetCore.Authentication.IAuthenticationService authentication, IMessageBus bus)
    {
        var read = context.Request.Method == "GET" && context.Request.Path == "/api/v1/integration/benjii-prime/status";
        var plan = context.Request.Method == "POST" && context.Request.Path == "/api/v1/integration/benjii-prime/plan";
        if ((!read && !plan) || !context.Request.Headers.Authorization.ToString().StartsWith("Bearer ", StringComparison.OrdinalIgnoreCase))
        {
            await next(context);
            return;
        }

        var correlationId = Guid.TryParse(context.Request.Headers["x-correlation-id"].FirstOrDefault(), out var supplied)
            ? supplied.ToString() : Guid.NewGuid().ToString();
        context.Request.Headers["x-correlation-id"] = correlationId;
        var tenant = configuration["Benjii:BrowserAuthentication:TenantId"];
        var audience = configuration["Benjii:BrowserAuthentication:Audience"];
        var role = configuration[$"Benjii:BrowserAuthentication:{(read ? "ReadRole" : "PlanRole")}"];
        var scope = configuration["Benjii:BrowserAuthentication:DelegatedScope"];
        var signer = context.RequestServices.GetService<ILickSigner>();
        if (!Guid.TryParse(tenant, out _) || string.IsNullOrWhiteSpace(audience) || string.IsNullOrWhiteSpace(role)
            || string.IsNullOrWhiteSpace(scope) || signer is null)
        {
            await RejectAsync(context, bus, correlationId, "BENJII_BROWSER_AUTH_NOT_CONFIGURED", 503);
            return;
        }

        AuthenticateResult result;
        try
        {
            result = await authentication.AuthenticateAsync(context, BenjiiWindowAuthentication.Scheme);
        }
        catch (Exception)
        {
            await RejectAsync(context, bus, correlationId, "BENJII_USER_AUTH_UNAVAILABLE", 503);
            return;
        }
        var principal = result.Principal;
        if (!result.Succeeded || principal?.Identity?.IsAuthenticated != true)
        {
            await RejectAsync(context, bus, correlationId, "BENJII_USER_AUTH_REQUIRED", 401);
            return;
        }
        if (!string.Equals(principal.FindFirstValue("tid"), tenant, StringComparison.OrdinalIgnoreCase)
            || string.IsNullOrWhiteSpace(principal.FindFirstValue("oid")) || !principal.IsInRole(role)
            || !(principal.FindFirstValue("scp") ?? string.Empty).Split(' ', StringSplitOptions.RemoveEmptyEntries).Contains(scope, StringComparer.Ordinal)
            || string.Equals(principal.FindFirstValue("idtyp"), "app", StringComparison.OrdinalIgnoreCase))
        {
            await RejectAsync(context, bus, correlationId, "BENJII_USER_NOT_ENTITLED", 403);
            return;
        }

        context.User = principal;
        var body = string.Empty;
        if (plan)
        {
            context.Request.EnableBuffering();
            using var reader = new StreamReader(context.Request.Body, leaveOpen: true);
            body = await reader.ReadToEndAsync(context.RequestAborted);
            context.Request.Body.Position = 0;
        }
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        context.Request.Headers["x-lick-sig"] = signer.Sign(body, timestamp);
        context.Request.Headers["x-lick-ts"] = timestamp.ToString(System.Globalization.CultureInfo.InvariantCulture);
        context.Request.Headers["x-lick-variant"] = "sovereign";
        context.Request.Headers["x-uv-mode"] = "standard";
        context.Request.Headers["x-omnivision-enabled"] = "true";
        context.Request.Headers["x-quantum-handshake"] = "true";
        await next(context);
    }

    private async Task RejectAsync(HttpContext context, IMessageBus bus, string correlationId, string code, int status)
    {
        var envelope = new
        {
            eventType = "benjii.window.authentication.rejected", correlationId, causationId = correlationId,
            timestampUtc = DateTimeOffset.UtcNow, severity = "HIGH", source = "InspectorGadget.BenjiiWindow",
            error = new { code }
        };
        logger.LogWarning("{AuthenticationEvent}", JsonSerializer.Serialize(envelope));
        try
        {
            await bus.PublishAsync("korenet-vault-errors", envelope);
        }
        catch (Exception)
        {
            logger.LogError("{AuthenticationEvent}", JsonSerializer.Serialize(new
            {
                eventType = "benjii.window.error.delivery.failed", correlationId, severity = "HIGH",
                source = "InspectorGadget.BenjiiWindow", timestampUtc = DateTimeOffset.UtcNow
            }));
            status = 503;
            code = "BENJII_AUTH_ERROR_DELIVERY_FAILED";
        }
        context.Response.StatusCode = status;
        await context.Response.WriteAsJsonAsync(new { error = code, correlationId });
    }
}