using KoreNet.Common.Interfaces;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Logging;
using System.Diagnostics;

namespace KoreNet.Shared.Middleware;

/// <summary>
/// ASP.NET Core middleware that logs structured audit entries for every inbound HTTP request.
/// Captures method, path, status code, duration, and correlation ID.
/// Exempt paths: /health, /healthz, /readyz, /metrics, /favicon.ico
/// </summary>
public sealed class AuditMiddleware
{
    private readonly RequestDelegate _next;
    private readonly ILogger<AuditMiddleware> _logger;
    private static readonly HashSet<string> ExemptPaths = new(StringComparer.OrdinalIgnoreCase)
    {
        "/health", "/healthz", "/readyz", "/metrics", "/favicon.ico", "/robots.txt"
    };

    public AuditMiddleware(RequestDelegate next, ILogger<AuditMiddleware> logger)
    {
        _next = next ?? throw new ArgumentNullException(nameof(next));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public async Task InvokeAsync(HttpContext httpContext, ICorrelationContextAccessor accessor)
    {
        var path = httpContext.Request.Path.Value ?? "/";

        // Skip audit for health/metrics endpoints
        if (ExemptPaths.Contains(path) || path.StartsWith("/health", StringComparison.OrdinalIgnoreCase))
        {
            await _next(httpContext);
            return;
        }

        var sw = Stopwatch.StartNew();
        Exception? caught = null;

        try
        {
            await _next(httpContext);
        }
        catch (Exception ex)
        {
            caught = ex;
            throw;
        }
        finally
        {
            sw.Stop();
            var ctx = accessor.Context;
            var statusCode = caught is not null ? 500 : httpContext.Response.StatusCode;

            _logger.LogInformation(
                "HTTP_AUDIT {@AuditEntry}",
                new
                {
                    type = "http_request",
                    method = httpContext.Request.Method,
                    path,
                    statusCode,
                    durationMs = sw.ElapsedMilliseconds,
                    correlationId = ctx?.CorrelationId ?? "unknown",
                    koreId = ctx?.KoreId,
                    uetr = ctx?.Uetr,
                    userId = ctx?.UserId,
                    corridor = ctx?.Corridor,
                    serviceName = ctx?.ServiceName,
                    timestamp = DateTime.UtcNow,
                    error = caught?.Message
                });
        }
    }
}
