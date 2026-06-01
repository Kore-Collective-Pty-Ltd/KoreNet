using KoreNet.Common.Interfaces;
using KoreNet.Shared.Constants;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Logging;

namespace KoreNet.Shared.Middleware;

/// <summary>
/// ASP.NET Core middleware that extracts or creates a CorrelationContext for every request.
/// Propagates X-Correlation-Id, X-Kore-Id, X-UETR, and X-Trace-Id headers inbound/outbound.
/// This middleware MUST be registered early in the pipeline (before controllers and services).
/// </summary>
public sealed class CorrelationMiddleware
{
    private readonly RequestDelegate _next;
    private readonly ILogger<CorrelationMiddleware> _logger;
    private readonly string _serviceName;

    public CorrelationMiddleware(
        RequestDelegate next,
        ILogger<CorrelationMiddleware> logger,
        string serviceName = "korenet-service")
    {
        _next = next ?? throw new ArgumentNullException(nameof(next));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
        _serviceName = serviceName;
    }

    public async Task InvokeAsync(HttpContext httpContext, ICorrelationContextAccessor accessor)
    {
        var headers = httpContext.Request.Headers;

        // Extract or generate correlation ID
        var correlationId = headers.TryGetValue(KoreNetConstants.Headers.CorrelationId, out var cid) && !string.IsNullOrWhiteSpace(cid)
            ? cid.ToString()
            : headers.TryGetValue(KoreNetConstants.Headers.RequestId, out var rid) && !string.IsNullOrWhiteSpace(rid)
                ? rid.ToString()
                : Guid.NewGuid().ToString("N");

        var koreId = headers.TryGetValue(KoreNetConstants.Headers.KoreId, out var kid) ? kid.ToString() : null;
        var uetr = headers.TryGetValue(KoreNetConstants.Headers.UETR, out var u) ? u.ToString() : null;
        var traceId = headers.TryGetValue("X-Trace-Id", out var tid) ? tid.ToString() : null;
        var spanId = headers.TryGetValue("X-Span-Id", out var sid) ? sid.ToString() : null;
        var corridor = headers.TryGetValue("X-Corridor", out var cor) ? cor.ToString() : null;
        var userId = httpContext.User?.Identity?.Name;

        // Build and set the correlation context
        accessor.Context = CorrelationContext.From(
            correlationId: correlationId,
            serviceName: _serviceName,
            userId: userId,
            koreId: koreId,
            uetr: uetr,
            traceId: traceId,
            spanId: spanId,
            corridor: corridor);

        // Propagate correlation ID back in the response
        httpContext.Response.OnStarting(() =>
        {
            httpContext.Response.Headers.TryAdd(KoreNetConstants.Headers.CorrelationId, correlationId);
            if (!string.IsNullOrEmpty(koreId))
                httpContext.Response.Headers.TryAdd(KoreNetConstants.Headers.KoreId, koreId);
            return Task.CompletedTask;
        });

        _logger.LogDebug(
            "Request {Method} {Path} CorrelationId={CorrelationId} KoreId={KoreId} UETR={UETR}",
            httpContext.Request.Method,
            httpContext.Request.Path,
            correlationId, koreId, uetr);

        await _next(httpContext);
    }
}
