using Grpc.Core;
using KoreQuantum.Module.Protos;
using static KoreQuantum.Module.Protos.KoreQuantumService;

namespace KoreQuantum.Module.Services;

/// <summary>
/// gRPC adapter for KoreQuantumService.
/// Fail-gated: validates all inputs, delegates to domain service, propagates errors as RpcException.
/// No in-memory storage. No hardcoded values.
/// </summary>
public sealed class KoreQuantumGrpcService : KoreQuantumServiceBase
{
    private readonly IKoreQuantumService _service;
    private readonly ILogger<KoreQuantumGrpcService> _logger;

    public KoreQuantumGrpcService(IKoreQuantumService service, ILogger<KoreQuantumGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<ConvertResponse> Convert(ConvertRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.ValuationId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "ValuationId is required."));

        try
        {
            var result = await _service.ConvertValuationAsync(request.ValuationId, request.RequestedBy);
            return new ConvertResponse { LiquidityToken = result.LiquidityToken, Status = result.Status, Signature = result.Signature };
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
            var result = await _service.GetValuationAsync(request.ValuationId);
            if (result is null)
                throw new RpcException(new Status(StatusCode.NotFound, $"Valuation '{request.ValuationId}' not found."));
            return new GetValuationResponse { Id = result.Id, Source = result.Source, Amount = result.Amount, Currency = result.Currency, Status = result.Status };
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
            if (result is null)
                throw new RpcException(new Status(StatusCode.NotFound, $"Liquidity token '{request.TokenId}' not found."));
            return new GetLiquidityTokenResponse { Id = result.Id, ValuationId = result.ValuationId, Token = result.Token, Status = result.Status };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreQuantumGrpcService.GetLiquidityToken failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetLiquidityToken failed: {ex.Message}"));
        }
    }
}
