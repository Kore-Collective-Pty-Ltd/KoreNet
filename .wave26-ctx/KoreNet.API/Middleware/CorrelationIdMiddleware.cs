using System.Diagnostics;

namespace KoreNet.API.Middleware
{
    /// <summary>
    /// Propagates a safe correlation identifier for audit and incident tracing.
    /// Untrusted client headers cannot inject arbitrary log text.
    /// </summary>
    public sealed class CorrelationIdMiddleware
    {
        private const string CorrelationIdHeader = "X-Correlation-Id";
        private readonly RequestDelegate _next;
        private readonly ILogger<CorrelationIdMiddleware> _logger;

        public CorrelationIdMiddleware(RequestDelegate next, ILogger<CorrelationIdMiddleware> logger)
        {
            _next = next;
            _logger = logger;
        }

        private static bool IsSafe(string? value) =>
            !string.IsNullOrWhiteSpace(value) &&
            value.Length <= 128 &&
            value.All(c => char.IsAsciiLetterOrDigit(c) || c is '-' or '_' or '.' or ':');

        public async Task InvokeAsync(HttpContext context)
        {
            var supplied = context.Request.Headers[CorrelationIdHeader].FirstOrDefault();
            var correlationId = IsSafe(supplied) ? supplied! :
                Activity.Current?.TraceId.ToString() ?? Guid.NewGuid().ToString("N");

            context.Items["CorrelationId"] = correlationId;
            context.Response.OnStarting(() =>
            {
                context.Response.Headers[CorrelationIdHeader] = correlationId;
                return Task.CompletedTask;
            });

            using (_logger.BeginScope(new Dictionary<string, object> { ["CorrelationId"] = correlationId }))
            {
                await _next(context);
            }
        }
    }
}
