using Microsoft.AspNetCore.Http;
using KoreNet.Platform.Contracts;

namespace KoreNet.Platform.Hosting;

/// <summary>
/// Establishes the ambient <see cref="CorrelationContext"/> for each request from
/// <c>X-Correlation-Id</c> / <c>X-Causation-Id</c> headers (generating a correlation id when
/// absent), derives a lightweight principal from headers/claims, and echoes the correlation
/// id back on the response. Every downstream log, event, and tool call inherits this context.
/// </summary>
public sealed class CorrelationMiddleware
{
    /// <summary>The <see cref="HttpContext.Items"/> key holding the request's <see cref="CorrelationContext"/>.</summary>
    public const string ItemsKey = "korenet.platform.correlation";

    private readonly RequestDelegate _next;

    public CorrelationMiddleware(RequestDelegate next) => _next = next;

    public async Task InvokeAsync(HttpContext httpContext)
    {
        var correlationId = FirstHeader(httpContext, "X-Correlation-Id") ?? Guid.NewGuid().ToString("D");
        var causationId = FirstHeader(httpContext, "X-Causation-Id");
        var tenantId = FirstHeader(httpContext, "X-Tenant-Id");

        var principal = BuildPrincipal(httpContext, tenantId);
        var context = new CorrelationContext
        {
            CorrelationId = correlationId,
            CausationId = causationId,
            TenantId = tenantId ?? principal.TenantId,
            Principal = principal,
        };

        httpContext.Items[ItemsKey] = context;
        httpContext.Response.Headers["X-Correlation-Id"] = correlationId;

        await _next(httpContext).ConfigureAwait(false);
    }

    private static string? FirstHeader(HttpContext ctx, string name) =>
        ctx.Request.Headers.TryGetValue(name, out var v) && v.Count > 0 ? v[0] : null;

    private static PlatformPrincipal BuildPrincipal(HttpContext ctx, string? tenantId)
    {
        var user = ctx.User;
        if (user?.Identity?.IsAuthenticated != true)
            return tenantId is null ? PlatformPrincipal.Anonymous : new PlatformPrincipal { TenantId = tenantId };

        var roles = user.FindAll(System.Security.Claims.ClaimTypes.Role).Select(c => c.Value)
            .Concat(user.FindAll("roles").Select(c => c.Value));
        var perms = user.FindAll("permissions").Select(c => c.Value)
            .Concat(user.FindAll("scope").SelectMany(c => c.Value.Split(' ', StringSplitOptions.RemoveEmptyEntries)));

        var id = user.FindFirst("oid")?.Value
                 ?? user.FindFirst(System.Security.Claims.ClaimTypes.NameIdentifier)?.Value
                 ?? user.Identity?.Name
                 ?? "authenticated";

        return new PlatformPrincipal
        {
            Id = id,
            TenantId = tenantId ?? user.FindFirst("tid")?.Value,
            Roles = new HashSet<string>(roles, StringComparer.OrdinalIgnoreCase),
            Permissions = new HashSet<string>(perms, StringComparer.OrdinalIgnoreCase),
        };
    }
}
