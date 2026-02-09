using System;
using System.Threading.Tasks;
using Grpc.Core;
using Grpc.Core.Interceptors;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Services;
using System.Security.Cryptography;

namespace Common.Fabric.Interceptors
{
    /// <summary>
    /// KoreID gRPC Interceptor - Propagates KoreID across gRPC calls
    /// Version: 7.7.7 - Genesis Celestial Quantum State Orchestrated Infinite Grandmaster World Expert Military
    /// 
    /// Features:
    /// - Extracts KoreID from incoming gRPC metadata
    /// - Generates new KoreID if not present
    /// - Propagates KoreID to outgoing gRPC calls
    /// - Logs correlation for audit trail
    /// 
    /// Concurrency: Thread-safe for parallel 20 operations
    /// </summary>
    public class KoreIdGrpcInterceptor : Interceptor
    {
        private readonly ILogger<KoreIdGrpcInterceptor> _logger;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;

        public const string KOREID_METADATA_KEY = "x-koreid";
        public const string CORRELATION_ID_METADATA_KEY = "x-correlation-id";
        public const string TRACE_ID_METADATA_KEY = "x-trace-id";
        public const string LICK_SIGNATURE_METADATA_KEY = "x-lick-signature";
        public const string CELESTIAL_STATE_METADATA_KEY = "x-celestial-state";

        public KoreIdGrpcInterceptor(
            ILogger<KoreIdGrpcInterceptor> logger,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
        }

        public override async Task<TResponse> UnaryServerHandler<TRequest, TResponse>(
            TRequest request,
            ServerCallContext context,
            UnaryServerMethod<TRequest, TResponse> continuation)
        {
            var startTime = DateTime.UtcNow;
            var koreId = ExtractOrGenerateKoreId(context);
            var correlationId = ExtractCorrelationId(context);
            var traceId = ExtractTraceId(context);

            // Add to response headers
            context.ResponseTrailers.Add(KOREID_METADATA_KEY, koreId);
            context.ResponseTrailers.Add(CORRELATION_ID_METADATA_KEY, correlationId);
            context.ResponseTrailers.Add(TRACE_ID_METADATA_KEY, traceId);

            _logger.LogInformation(
                "gRPC KoreID Correlation: {KoreId} | Method: {Method} | CorrelationId: {CorrelationId}",
                koreId, context.Method, correlationId);

            try
            {
                var response = await continuation(request, context);

                var duration = (DateTime.UtcNow - startTime).TotalMilliseconds;

                await _auditTrail.LogAsync("GrpcKoreIdCorrelationCompleted", new
                {
                    koreId,
                    correlationId,
                    traceId,
                    method = context.Method,
                    durationMs = duration
                });

                _logger.LogInformation(
                    "gRPC KoreID Correlation Completed: {KoreId} | Method: {Method} | Duration: {Duration}ms",
                    koreId, context.Method, duration);

                return response;
            }
            catch (Exception ex)
            {
                var duration = (DateTime.UtcNow - startTime).TotalMilliseconds;

                await _auditTrail.LogAsync("GrpcKoreIdCorrelationFailed", new
                {
                    koreId,
                    correlationId,
                    traceId,
                    method = context.Method,
                    error = ex.Message,
                    durationMs = duration
                });

                _logger.LogError(ex,
                    "gRPC KoreID Correlation Failed: {KoreId} | Method: {Method} | Error: {Error}",
                    koreId, context.Method, ex.Message);

                throw;
            }
        }

        public override AsyncUnaryCall<TResponse> AsyncUnaryCall<TRequest, TResponse>(
            TRequest request,
            ClientInterceptorContext<TRequest, TResponse> context,
            AsyncUnaryCallContinuation<TRequest, TResponse> continuation)
        {
            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            var correlationId = $"CORR-{DateTime.UtcNow:yyyyMMddHHmmssffff}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 48);
            var traceId = $"TRACE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";

            // Add KoreID to outgoing metadata
            var metadata = context.Options.Headers ?? new Metadata();
            metadata.Add(KOREID_METADATA_KEY, koreId);
            metadata.Add(CORRELATION_ID_METADATA_KEY, correlationId);
            metadata.Add(TRACE_ID_METADATA_KEY, traceId);

            var newOptions = context.Options.WithHeaders(metadata);
            var newContext = new ClientInterceptorContext<TRequest, TResponse>(
                context.Method,
                context.Host,
                newOptions);

            _logger.LogInformation(
                "gRPC Client KoreID Propagation: {KoreId} | Method: {Method}",
                koreId, context.Method.FullName);

            return continuation(request, newContext);
        }

        public override AsyncServerStreamingCall<TResponse> AsyncServerStreamingCall<TRequest, TResponse>(
            TRequest request,
            ClientInterceptorContext<TRequest, TResponse> context,
            AsyncServerStreamingCallContinuation<TRequest, TResponse> continuation)
        {
            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            var correlationId = $"CORR-{DateTime.UtcNow:yyyyMMddHHmmssffff}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 48);

            var metadata = context.Options.Headers ?? new Metadata();
            metadata.Add(KOREID_METADATA_KEY, koreId);
            metadata.Add(CORRELATION_ID_METADATA_KEY, correlationId);

            var newOptions = context.Options.WithHeaders(metadata);
            var newContext = new ClientInterceptorContext<TRequest, TResponse>(
                context.Method,
                context.Host,
                newOptions);

            _logger.LogInformation(
                "gRPC Streaming Client KoreID Propagation: {KoreId} | Method: {Method}",
                koreId, context.Method.FullName);

            return continuation(request, newContext);
        }

        private string ExtractOrGenerateKoreId(ServerCallContext context)
        {
            var koreIdEntry = context.RequestHeaders.Get(KOREID_METADATA_KEY);
            if (koreIdEntry != null && !string.IsNullOrWhiteSpace(koreIdEntry.Value))
            {
                return koreIdEntry.Value;
            }

            var correlationEntry = context.RequestHeaders.Get(CORRELATION_ID_METADATA_KEY);
            if (correlationEntry != null && !string.IsNullOrWhiteSpace(correlationEntry.Value))
            {
                return correlationEntry.Value;
            }

            return _koreIdService.GenerateKoreId(KoreIdType.Transaction);
        }

        private string ExtractCorrelationId(ServerCallContext context)
        {
            var entry = context.RequestHeaders.Get(CORRELATION_ID_METADATA_KEY);
            if (entry != null && !string.IsNullOrWhiteSpace(entry.Value))
            {
                return entry.Value;
            }

            return $"CORR-{DateTime.UtcNow:yyyyMMddHHmmssffff}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 48);
        }

        private string ExtractTraceId(ServerCallContext context)
        {
            var entry = context.RequestHeaders.Get(TRACE_ID_METADATA_KEY);
            if (entry != null && !string.IsNullOrWhiteSpace(entry.Value))
            {
                return entry.Value;
            }

            return $"TRACE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        }
    }
}
