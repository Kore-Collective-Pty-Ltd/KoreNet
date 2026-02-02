using System;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Services;
using System.Security.Cryptography;

namespace Common.Fabric.Middleware
{
    /// <summary>
    /// KoreID Correlation Middleware - Propagates KoreID across HTTP requests
    /// Version: 7.7.7 - Genesis Celestial Quantum State Orchestrated Infinite Grandmaster World Expert Military
    /// 
    /// Features:
    /// - Extracts KoreID from incoming request headers (X-KoreID, X-Correlation-ID)
    /// - Generates new KoreID if not present
    /// - Propagates KoreID to response headers
    /// - Stores KoreID in HttpContext.Items for downstream access
    /// - Logs correlation for audit trail
    /// 
    /// Concurrency: Thread-safe for parallel 20 operations
    /// </summary>
    public class KoreIdCorrelationMiddleware
    {
        private readonly RequestDelegate _next;
        private readonly ILogger<KoreIdCorrelationMiddleware> _logger;

        public const string KOREID_HEADER = "X-KoreID";
        public const string CORRELATION_ID_HEADER = "X-Correlation-ID";
        public const string TRACE_ID_HEADER = "X-Trace-ID";
        public const string LICK_SIGNATURE_HEADER = "X-LICK-Signature";
        public const string CELESTIAL_STATE_HEADER = "X-Celestial-State";
        public const string KOREID_CONTEXT_KEY = "KoreID";
        public const string CORRELATION_CONTEXT_KEY = "CorrelationId";

        public KoreIdCorrelationMiddleware(
            RequestDelegate next,
            ILogger<KoreIdCorrelationMiddleware> logger)
        {
            _next = next;
            _logger = logger;
        }

        public async Task InvokeAsync(
            HttpContext context,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail)
        {
            var startTime = DateTime.UtcNow;

            // Extract or generate KoreID
            var koreId = ExtractKoreId(context, koreIdService);
            var correlationId = ExtractCorrelationId(context);
            var traceId = ExtractTraceId(context);

            // Store in HttpContext for downstream access
            context.Items[KOREID_CONTEXT_KEY] = koreId;
            context.Items[CORRELATION_CONTEXT_KEY] = correlationId;
            context.Items["TraceId"] = traceId;
            context.Items["RequestStartTime"] = startTime;

            // Add to response headers for propagation
            context.Response.OnStarting(() =>
            {
                context.Response.Headers[KOREID_HEADER] = koreId;
                context.Response.Headers[CORRELATION_ID_HEADER] = correlationId;
                context.Response.Headers[TRACE_ID_HEADER] = traceId;
                return Task.CompletedTask;
            });

            // Log correlation start
            _logger.LogInformation(
                "KoreID Correlation: {KoreId} | CorrelationId: {CorrelationId} | TraceId: {TraceId} | Path: {Path} | Method: {Method}",
                koreId, correlationId, traceId, context.Request.Path, context.Request.Method);

            try
            {
                await _next(context);

                var duration = (DateTime.UtcNow - startTime).TotalMilliseconds;

                // Log correlation completion
                await auditTrail.LogAsync("KoreIdCorrelationCompleted", new
                {
                    koreId,
                    correlationId,
                    traceId,
                    path = context.Request.Path.Value,
                    method = context.Request.Method,
                    statusCode = context.Response.StatusCode,
                    durationMs = duration
                });

                _logger.LogInformation(
                    "KoreID Correlation Completed: {KoreId} | Status: {StatusCode} | Duration: {Duration}ms",
                    koreId, context.Response.StatusCode, duration);
            }
            catch (Exception ex)
            {
                var duration = (DateTime.UtcNow - startTime).TotalMilliseconds;

                await auditTrail.LogAsync("KoreIdCorrelationFailed", new
                {
                    koreId,
                    correlationId,
                    traceId,
                    path = context.Request.Path.Value,
                    method = context.Request.Method,
                    error = ex.Message,
                    durationMs = duration
                });

                _logger.LogError(ex,
                    "KoreID Correlation Failed: {KoreId} | Error: {Error} | Duration: {Duration}ms",
                    koreId, ex.Message, duration);

                throw;
            }
        }

        private string ExtractKoreId(HttpContext context, IKoreIdService koreIdService)
        {
            // Try to extract from headers
            if (context.Request.Headers.TryGetValue(KOREID_HEADER, out var koreIdHeader) &&
                !string.IsNullOrWhiteSpace(koreIdHeader))
            {
                return koreIdHeader.ToString();
            }

            // Try correlation ID as fallback
            if (context.Request.Headers.TryGetValue(CORRELATION_ID_HEADER, out var correlationHeader) &&
                !string.IsNullOrWhiteSpace(correlationHeader))
            {
                return correlationHeader.ToString();
            }

            // Generate new KoreID
            return koreIdService.GenerateKoreId(KoreIdType.Transaction);
        }

        private string ExtractCorrelationId(HttpContext context)
        {
            if (context.Request.Headers.TryGetValue(CORRELATION_ID_HEADER, out var correlationHeader) &&
                !string.IsNullOrWhiteSpace(correlationHeader))
            {
                return correlationHeader.ToString();
            }

            return $"CORR-{DateTime.UtcNow:yyyyMMddHHmmssffff}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 48);
        }

        private string ExtractTraceId(HttpContext context)
        {
            if (context.Request.Headers.TryGetValue(TRACE_ID_HEADER, out var traceHeader) &&
                !string.IsNullOrWhiteSpace(traceHeader))
            {
                return traceHeader.ToString();
            }

            return $"TRACE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        }
    }

    /// <summary>
    /// Extension methods for KoreID correlation middleware
    /// </summary>
    public static class KoreIdCorrelationMiddlewareExtensions
    {
        /// <summary>
        /// Adds KoreID correlation middleware to the pipeline
        /// </summary>
        public static IApplicationBuilder UseKoreIdCorrelation(this IApplicationBuilder app)
        {
            return app.UseMiddleware<KoreIdCorrelationMiddleware>();
        }

        /// <summary>
        /// Gets the KoreID from the current HttpContext
        /// </summary>
        public static string? GetKoreId(this HttpContext context)
        {
            if (context.Items.TryGetValue(KoreIdCorrelationMiddleware.KOREID_CONTEXT_KEY, out var koreId))
            {
                return koreId?.ToString();
            }
            return null;
        }

        /// <summary>
        /// Gets the CorrelationId from the current HttpContext
        /// </summary>
        public static string? GetCorrelationId(this HttpContext context)
        {
            if (context.Items.TryGetValue(KoreIdCorrelationMiddleware.CORRELATION_CONTEXT_KEY, out var correlationId))
            {
                return correlationId?.ToString();
            }
            return null;
        }
    }
}
