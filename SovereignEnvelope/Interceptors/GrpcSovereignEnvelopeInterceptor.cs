using System.Text.Json;
using Grpc.Core;
using Grpc.Core.Interceptors;
using Microsoft.Extensions.Logging;
using SovereignEnvelope.Models;
using SovereignEnvelope.Validation;

namespace SovereignEnvelope.Interceptors;

/// <summary>
/// gRPC server interceptor that enforces SovereignEnvelope on all unary and streaming calls.
/// The envelope is expected in the gRPC metadata key "x-sovereign-envelope".
/// Fail-closed: missing or invalid envelope throws <see cref="RpcException"/> with
/// status UNAUTHENTICATED or INVALID_ARGUMENT.
/// </summary>
public sealed class GrpcSovereignEnvelopeInterceptor : Interceptor
{
    private readonly ILogger<GrpcSovereignEnvelopeInterceptor> _logger;

    public GrpcSovereignEnvelopeInterceptor(ILogger<GrpcSovereignEnvelopeInterceptor> logger)
    {
        _logger = logger;
    }

    public override async Task<TResponse> UnaryServerHandler<TRequest, TResponse>(
        TRequest request,
        ServerCallContext context,
        UnaryServerMethod<TRequest, TResponse> continuation)
    {
        ValidateEnvelope(context);
        return await continuation(request, context);
    }

    public override async Task ServerStreamingServerHandler<TRequest, TResponse>(
        TRequest request,
        IServerStreamWriter<TResponse> responseStream,
        ServerCallContext context,
        ServerStreamingServerMethod<TRequest, TResponse> continuation)
    {
        ValidateEnvelope(context);
        await continuation(request, responseStream, context);
    }

    public override async Task<TResponse> ClientStreamingServerHandler<TRequest, TResponse>(
        IAsyncStreamReader<TRequest> requestStream,
        ServerCallContext context,
        ClientStreamingServerMethod<TRequest, TResponse> continuation)
    {
        ValidateEnvelope(context);
        return await continuation(requestStream, context);
    }

    public override async Task DuplexStreamingServerHandler<TRequest, TResponse>(
        IAsyncStreamReader<TRequest> requestStream,
        IServerStreamWriter<TResponse> responseStream,
        ServerCallContext context,
        DuplexStreamingServerMethod<TRequest, TResponse> continuation)
    {
        ValidateEnvelope(context);
        await continuation(requestStream, responseStream, context);
    }

    private void ValidateEnvelope(ServerCallContext context)
    {
        var envelopeHeader = context.RequestHeaders.GetValue("x-sovereign-envelope");

        SovereignEnvelopeModel? envelope = null;
        if (!string.IsNullOrWhiteSpace(envelopeHeader))
        {
            try
            {
                envelope = JsonSerializer.Deserialize<SovereignEnvelopeModel>(envelopeHeader);
            }
            catch (JsonException ex)
            {
                _logger.LogWarning(ex, "Failed to deserialise x-sovereign-envelope gRPC metadata.");
            }
        }

        var result = EnvelopeValidator.Validate(envelope, requireSignatures: false);
        if (!result.IsValid)
        {
            _logger.LogWarning(
                "gRPC SovereignEnvelope validation failed: {Code} — {Message} — Method={Method}",
                result.ErrorCode, result.ErrorMessage, context.Method);

            var status = result.ErrorCode == "ENVELOPE_MISSING"
                ? new Status(StatusCode.InvalidArgument, result.ErrorMessage ?? "Envelope missing")
                : new Status(StatusCode.Unauthenticated, result.ErrorMessage ?? "Envelope invalid");

            throw new RpcException(status);
        }
    }
}
