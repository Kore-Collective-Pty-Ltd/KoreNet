using System.Security.Claims;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Options;
using KoreNet.Platform.Contracts;

namespace KoreNet.Platform.Hosting;

/// <summary>
/// Establishes the ambient <see cref="CorrelationContext"/> for each request from
/// <c>X-Correlation-Id</c> / <c>X-Causation-Id</c> headers (generating a correlation id when
/// absent), projects the authenticated <see cref="HttpContext.User"/> onto a
/// <see cref="PlatformPrincipal"/> (RBAC roles/permissions + ABAC attributes) per
/// <see cref="PlatformSecurityOptions"/>, and echoes the correlation id back on the response.
/// Every downstream log, event, and tool call inherits this context.
/// </summary>
public sealed class CorrelationMiddleware
{
    /// <summary>The <see cref="HttpContext.Items"/> key holding the request's <see cref="CorrelationContext"/>.</summary>
    public const string ItemsKey = "korenet.platform.correlation";

    private readonly RequestDelegate _next;
    private readonly PlatformSecurityOptions _security;

    public CorrelationMiddleware(RequestDelegate next, IOptions<PlatformSecurityOptions>? security = null)
    {
        _next = next;
        _security = security?.Value ?? new PlatformSecurityOptions();
    }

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

    private PlatformPrincipal BuildPrincipal(HttpContext ctx, string? tenantId)
    {
        var user = ctx.User;
        if (user?.Identity?.IsAuthenticated != true)
            return tenantId is null ? PlatformPrincipal.Anonymous : new PlatformPrincipal { TenantId = tenantId };

        var roles = ClaimValues(user, _security.RoleClaimTypes);
        var permissions = ClaimValues(user, _security.PermissionClaimTypes)
            .Concat(_security.ScopeClaimTypes
                .SelectMany(t => user.FindAll(t))
                .SelectMany(c => c.Value.Split(' ', StringSplitOptions.RemoveEmptyEntries)));

        var agentId = FirstClaim(user, new[] { _security.AgentClaimType });
        var id = FirstClaim(user, _security.SubjectClaimTypes) ?? agentId ?? user.Identity?.Name ?? "authenticated";
        var tenant = tenantId ?? FirstClaim(user, _security.TenantClaimTypes);

        return new PlatformPrincipal
        {
            Id = id,
            TenantId = tenant,
            Roles = new HashSet<string>(roles, StringComparer.OrdinalIgnoreCase),
            Permissions = new HashSet<string>(permissions, StringComparer.OrdinalIgnoreCase),
            Attributes = BuildAttributes(user),
            IsAgent = agentId is not null,
            AgentId = agentId,
        };
    }

    private IReadOnlyDictionary<string, string> BuildAttributes(ClaimsPrincipal user)
    {
        var attributes = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);

        foreach (var claimType in _security.AbacClaimTypes)
        {
            var value = user.FindFirst(claimType)?.Value;
            if (value is not null) attributes[claimType] = value;
        }

        if (!string.IsNullOrEmpty(_security.AttributeClaimPrefix))
        {
            foreach (var claim in user.Claims)
            {
                if (claim.Type.StartsWith(_security.AttributeClaimPrefix, StringComparison.OrdinalIgnoreCase))
                {
                    var key = claim.Type[_security.AttributeClaimPrefix.Length..];
                    if (key.Length > 0) attributes[key] = claim.Value;
                }
            }
        }

        return attributes;
    }

    private static IEnumerable<string> ClaimValues(ClaimsPrincipal user, IEnumerable<string> claimTypes) =>
        claimTypes.SelectMany(t => user.FindAll(t)).Select(c => c.Value);

    private static string? FirstClaim(ClaimsPrincipal user, IEnumerable<string> claimTypes) =>
        claimTypes.Select(t => user.FindFirst(t)?.Value).FirstOrDefault(v => v is not null);
}
