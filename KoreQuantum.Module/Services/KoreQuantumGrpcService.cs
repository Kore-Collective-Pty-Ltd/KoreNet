using Grpc.Core;
using KoreQuantum.Module.Protos;

namespace KoreQuantum.Module.Services;

/// <summary>
/// gRPC adapter for KoreQuantumService.
/// Fail-gated: validates all inputs, delegates to domain service, propagates errors as RpcException.
/// No in-memory storage. No hardcoded values.
/// </summary>
public sealed class KoreQuantumGrpcService : global::KoreQuantum.Module.Protos.KoreQuantumService.KoreQuantumServiceBase
{
    private readonly IKoreQuantumService _service;
    private readonly ILogger<KoreQuantumGrpcService> _logger;

    public KoreQuantumGrpcService(IKoreQuantumService service, ILogger<KoreQuantumGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<ConvertResponse> ConvertValuation(ConvertRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.ValuationId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "ValuationId is required."));

        try
        {
            var result = await _service.ConvertValuationToLiquidityAsync(request.ValuationId, request.RequestedBy);
            return new ConvertResponse { LiquidityToken = result.LiquidityToken, Status = result.Status, Signature = result.Signed };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreQuantumGrpcService.Convert failed");
            throw new RpcException(new Status(StatusCode.Internal, $"Convert failed: {ex.Message}"));
        }
    }

    public override async Task<GetValuationResponse> GetValuation(GetValuationRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.ValuationId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "ValuationId is required."));

        try
        {
            // Resolve via liquidity token if valuation maps 1:1 to a token
            var tokens = await _service.ListLiquidityTokensAsync();
            var token = tokens.FirstOrDefault(t => t.ValuationId == request.ValuationId);
            if (token is null)
                throw new RpcException(new Status(StatusCode.NotFound, $"Valuation '{request.ValuationId}' not found."));
            return new GetValuationResponse
            {
                Id = token.ValuationId,
                Source = token.OwnerId,
                Amount = token.Value.ToString("F2"),
                Currency = token.Currency,
                Status = token.Status
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreQuantumGrpcService.GetValuation failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetValuation failed: {ex.Message}"));
        }
    }

    public override async Task<GetLiquidityTokenResponse> GetLiquidityToken(GetLiquidityTokenRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.TokenId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "TokenId is required."));

        try
        {
            var result = await _service.GetLiquidityTokenAsync(request.TokenId);
            return new GetLiquidityTokenResponse
            {
                Id = result.TokenId,
                ValuationId = result.ValuationId,
                Token = result.TokenId,
                Status = result.Status
            };
        }
        catch (KeyNotFoundException)
        {
            throw new RpcException(new Status(StatusCode.NotFound, $"Liquidity token '{request.TokenId}' not found."));
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreQuantumGrpcService.GetLiquidityToken failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetLiquidityToken failed: {ex.Message}"));
        }
    }
}
