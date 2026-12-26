using EternalGateway.Module.Services;

namespace EternalGateway.Module.Middleware;

/// <summary>
/// Validates that every inbound request carries a sovereign identity header
/// and that a live treaty exists for the requested scope before the request
/// reaches any controller.
/// </summary>
public sealed class TreatyValidationMiddleware
{
    private static readonly HashSet<string> _bypass = new(StringComparer.OrdinalIgnoreCase)
    {
        "/health", "/health/ready", "/health/live", "/"
    };

    private readonly RequestDelegate _next;

    public TreatyValidationMiddleware(RequestDelegate next) => _next = next;

    public async Task InvokeAsync(
        HttpContext ctx,
        ITreatyRegistryService registry,
        ILogger<TreatyValidationMiddleware> logger)
    {
        var path = ctx.Request.Path.Value ?? string.Empty;

        if (_bypass.Contains(path))
        {
            await _next(ctx);
            return;
        }

        if (IsRegistryBootstrapRoute(ctx))
        {
            await _next(ctx);
            return;
        }

        var callerSovereignId = ctx.Request.Headers["X-Sovereign-Id"].FirstOrDefault();
        var targetSovereignId = ctx.Request.Headers["X-Target-Sovereign-Id"].FirstOrDefault();
        var scope = ctx.Request.Headers["X-Sovereign-Scope"].FirstOrDefault();

        if (string.IsNullOrWhiteSpace(callerSovereignId) ||
            string.IsNullOrWhiteSpace(targetSovereignId) ||
            string.IsNullOrWhiteSpace(scope))
        {
            logger.LogWarning(
                "Treaty validation failed: missing sovereign headers. Path={Path} Caller={Caller}",
                path, callerSovereignId ?? "<null>");

            ctx.Response.StatusCode = StatusCodes.Status403Forbidden;
            await ctx.Response.WriteAsJsonAsync(new
            {
                Error = "SOVEREIGN_HEADERS_REQUIRED",
                Required = new[] { "X-Sovereign-Id", "X-Target-Sovereign-Id", "X-Sovereign-Scope" }
            });
            return;
        }

        var authorized = await registry.IsAuthorizedAsync(
            callerSovereignId, targetSovereignId, scope, ctx.RequestAborted);

        if (!authorized)
        {
            logger.LogWarning(
                "Treaty authorization denied. Caller={Caller} Target={Target} Scope={Scope} Path={Path}",
                callerSovereignId, targetSovereignId, scope, path);

            ctx.Response.StatusCode = StatusCodes.Status403Forbidden;
            await ctx.Response.WriteAsJsonAsync(new
            {
                Error = "NO_ACTIVE_TREATY",
                Caller = callerSovereignId,
                Target = targetSovereignId,
                Scope = scope
            });
            return;
        }

        ctx.Items["SovereignCallerId"] = callerSovereignId;
        ctx.Items["SovereignTargetId"] = targetSovereignId;
        ctx.Items["SovereignScope"] = scope;

        await _next(ctx);
    }

    private static bool IsRegistryBootstrapRoute(HttpContext ctx)
    {
        var path = ctx.Request.Path.Value ?? string.Empty;
        if (HttpMethods.IsPost(ctx.Request.Method) &&
            path.Equals("/api/v1/treaties/register", StringComparison.OrdinalIgnoreCase))
            return true;

        if (HttpMethods.IsGet(ctx.Request.Method) &&
            path.Equals("/api/v1/treaties/authorized", StringComparison.OrdinalIgnoreCase))
            return true;

        if (HttpMethods.IsGet(ctx.Request.Method) &&
            path.Equals("/api/v1/treaties/active", StringComparison.OrdinalIgnoreCase))
            return true;

        // Product registry bootstrap: registration and entitlement reads mirror
        // the treaty bootstrap surface — suspend/revoke still require treaty headers.
        if (path.StartsWith("/api/v1/products", StringComparison.OrdinalIgnoreCase))
        {
            if (HttpMethods.IsGet(ctx.Request.Method)) return true;
            if (HttpMethods.IsPost(ctx.Request.Method) &&
                (path.Equals("/api/v1/products/register", StringComparison.OrdinalIgnoreCase) ||
                 path.Equals("/api/v1/products/register/batch", StringComparison.OrdinalIgnoreCase)))
                return true;
        }

        return false;
    }
}
