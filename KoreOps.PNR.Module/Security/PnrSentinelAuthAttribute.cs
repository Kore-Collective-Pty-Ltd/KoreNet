using System.Security.Claims;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.Filters;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace KoreOps.PNR.Module.Security;

/// <summary>
/// Accepts SENTINEL_BEARER / CRM_API_KEY via Authorization Bearer or X-API-Key for PNR ops endpoints.
/// </summary>
[AttributeUsage(AttributeTargets.Class | AttributeTargets.Method)]
public sealed class PnrSentinelAuthAttribute : Attribute, IAuthorizationFilter
{
    public void OnAuthorization(AuthorizationFilterContext context)
    {
        var configuration = context.HttpContext.RequestServices.GetService<IConfiguration>();
        var expected = FirstResolved(
            Environment.GetEnvironmentVariable("SENTINEL_BEARER"),
            Environment.GetEnvironmentVariable("SENTINEL-BEARER"),
            configuration?["Escalation:Crm:CrmApiKey"],
            configuration?["CRM:ApiKey"],
            Environment.GetEnvironmentVariable("CRM_API_KEY"));

        var authHeader = context.HttpContext.Request.Headers.Authorization.FirstOrDefault();
        var bearer = authHeader?.StartsWith("Bearer ", StringComparison.OrdinalIgnoreCase) == true
            ? authHeader["Bearer ".Length..].Trim()
            : authHeader?.Trim();
        var apiKey = context.HttpContext.Request.Headers["X-API-Key"].FirstOrDefault();

        if (!string.IsNullOrWhiteSpace(expected)
            && (string.Equals(expected, bearer, StringComparison.Ordinal)
                || string.Equals(expected, apiKey, StringComparison.Ordinal)))
        {
            var identity = new ClaimsIdentity(new[]
            {
                new Claim("permission", "sentinel.admin"),
                new Claim(ClaimTypes.Name, "pnr-ops")
            }, "PnrSentinel");
            context.HttpContext.User = new ClaimsPrincipal(identity);
            return;
        }

        if (context.HttpContext.User.Identity?.IsAuthenticated == true
            && context.HttpContext.User.HasClaim("permission", "sentinel.admin"))
            return;

        context.Result = new UnauthorizedObjectResult(new { error = "PNR ops authentication required (SENTINEL_BEARER or sentinel.admin JWT)" });
    }

    private static string? FirstResolved(params string?[] values)
    {
        foreach (var value in values)
        {
            if (string.IsNullOrWhiteSpace(value))
                continue;

            var trimmed = value.Trim();
            if (trimmed.StartsWith("${", StringComparison.Ordinal) ||
                trimmed.StartsWith("#{", StringComparison.Ordinal) ||
                trimmed.Equals("placeholder", StringComparison.OrdinalIgnoreCase))
                continue;

            return trimmed;
        }

        return null;
    }
}
