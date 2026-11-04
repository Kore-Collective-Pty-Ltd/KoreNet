namespace FastPass.Module.Security;

/// <summary>
/// API-key gate for mutating endpoints. The key is resolved from
/// FastPass:ApiKey configuration or KORENET_API_KEY environment variable —
/// never inline. When no key is configured the middleware fails CLOSED
/// (503) rather than silently allowing unauthenticated settlement traffic.
/// Health/readiness paths are exempt for k8s probes.
/// </summary>
public sealed class ApiKeyMiddleware
{
    private static readonly HashSet<string> ExemptPrefixes = new(StringComparer.OrdinalIgnoreCase)
    {
        "/health", "/healthz", "/ready", "/live", "/swagger"
    };

    private readonly RequestDelegate _next;
    private readonly IConfiguration _config;
    private readonly ILogger<ApiKeyMiddleware> _logger;

    public ApiKeyMiddleware(RequestDelegate next, IConfiguration config,
        ILogger<ApiKeyMiddleware> logger)
    {
        _next = next;
        _config = config;
        _logger = logger;
    }

    public async Task InvokeAsync(HttpContext context)
    {
        if (context.Request.Method == HttpMethods.Get &&
            ExemptPrefixes.Any(p => context.Request.Path.StartsWithSegments(p)))
        {
            await _next(context);
            return;
        }

        var expected = _config["FastPass:ApiKey"]
            ?? Environment.GetEnvironmentVariable("KORENET_API_KEY");
        if (string.IsNullOrEmpty(expected))
        {
            _logger.LogError(
                "API key not configured — refusing request (fail-closed). " +
                "Set FastPass:ApiKey or KORENET_API_KEY.");
            context.Response.StatusCode = StatusCodes.Status503ServiceUnavailable;
            await context.Response.WriteAsJsonAsync(new { error = "auth_not_configured" });
            return;
        }

        if (!context.Request.Headers.TryGetValue("X-Api-Key", out var provided)
            || !string.Equals(provided, expected, StringComparison.Ordinal))
        {
            _logger.LogWarning("Rejected {Method} {Path}: missing or invalid API key",
                context.Request.Method, context.Request.Path);
            context.Response.StatusCode = StatusCodes.Status401Unauthorized;
            await context.Response.WriteAsJsonAsync(new { error = "unauthorized" });
            return;
        }

        await _next(context);
    }
}
