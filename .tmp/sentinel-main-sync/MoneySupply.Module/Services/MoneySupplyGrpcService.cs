using Grpc.Core;
using MoneySupply.Module.Protos;
using Microsoft.Extensions.Logging;

namespace MoneySupply.Module.Services;

public class MoneySupplyGrpcService : Protos.MoneySupplyService.MoneySupplyServiceBase
{
    private readonly IMoneySupplyService _service;
    private readonly ILogger<MoneySupplyGrpcService> _logger;

    public MoneySupplyGrpcService(
        IMoneySupplyService service,
        ILogger<MoneySupplyGrpcService> logger)
    {
        _service = service;
        _logger = logger;
    }

    public override async Task<GetLayerStateResponse> GetLayerState(
        GetLayerStateRequest request, ServerCallContext context)
    {
        try
        {

            var state = await _service.GetLayerStateAsync(request.Layer, request.Currency, context.CancellationToken);
            return new GetLayerStateResponse
            {
                Success = true,
                Layer = state.Layer,
                TotalSupply = state.TotalSupply.ToString(),
                CirculatingSupply = state.CirculatingSupply.ToString(),
                ReservedSupply = state.ReservedSupply.ToString(),
                Velocity = state.Velocity.ToString(),
                Multiplier = state.Multiplier.ToString(),
                Currency = state.Currency,
                LastUpdated = state.LastUpdated.Ticks
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetLayerState failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetLayerState failed: {ex.Message}"));
        }
    }

    public override async Task<GetAllLayerStatesResponse> GetAllLayerStates(
        GetAllLayerStatesRequest request, ServerCallContext context)
    {
        try
        {

            var aggregate = await _service.GetAllLayerStatesAsync(request.Currency, context.CancellationToken);
            var response = new GetAllLayerStatesResponse
            {
                Success = true,
                AggregateSupply = aggregate.AggregateSupply.ToString(),
                AggregateVelocity = aggregate.AggregateVelocity.ToString(),
                Timestamp = aggregate.Timestamp.Ticks
            };

            foreach (var layer in aggregate.Layers)
            {
                response.Layers.Add(new LayerStateInfo
                {
                    Layer = layer.Layer,
                    TotalSupply = layer.TotalSupply.ToString(),
                    CirculatingSupply = layer.CirculatingSupply.ToString(),
                    ReservedSupply = layer.ReservedSupply.ToString(),
                    Velocity = layer.Velocity.ToString(),
                    Multiplier = layer.Multiplier.ToString(),
                    Currency = layer.Currency
                });
            }

            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetAllLayerStates failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetAllLayerStates failed: {ex.Message}"));
        }
    }

    public override async Task<MintAtomicTokensResponse> MintAtomicTokens(
        MintAtomicTokensRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.MintAtomicTokensAsync(
                new Services.MintRequest(
                    request.Layer, decimal.Parse(request.Amount), request.Currency,
                    request.RecipientVault, request.AuthorizationId,
                    request.LickSignature, request.LickTimestamp),
                context.CancellationToken);

            return new MintAtomicTokensResponse
            {
                Success = result.Success,
                MintId = result.MintId ?? "",
                AmountMinted = result.AmountMinted.ToString(),
                TxHash = result.TxHash ?? "",
                NewTotalSupply = result.NewTotalSupply.ToString(),
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "MintAtomicTokens failed");
            throw new RpcException(new Status(StatusCode.Internal, $"MintAtomicTokens failed: {ex.Message}"));
        }
    }

    public override async Task<BurnAtomicTokensResponse> BurnAtomicTokens(
        BurnAtomicTokensRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.BurnAtomicTokensAsync(
                new Services.BurnRequest(
                    request.Layer, decimal.Parse(request.Amount), request.Currency,
                    request.SourceVault, request.Reason, request.AuthorizationId,
                    request.LickSignature, request.LickTimestamp),
                context.CancellationToken);

            return new BurnAtomicTokensResponse
            {
                Success = result.Success,
                BurnId = result.BurnId ?? "",
                AmountBurned = result.AmountBurned.ToString(),
                TxHash = result.TxHash ?? "",
                NewTotalSupply = result.NewTotalSupply.ToString(),
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "BurnAtomicTokens failed");
            throw new RpcException(new Status(StatusCode.Internal, $"BurnAtomicTokens failed: {ex.Message}"));
        }
    }

    public override async Task<TransferBetweenLayersResponse> TransferBetweenLayers(
        TransferBetweenLayersRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.TransferBetweenLayersAsync(
                new Services.LayerTransferRequest(
                    request.SourceLayer, request.TargetLayer,
                    decimal.Parse(request.Amount), request.Currency,
                    request.Reason, request.LickSignature, request.LickTimestamp),
                context.CancellationToken);

            return new TransferBetweenLayersResponse
            {
                Success = result.Success,
                TransferId = result.TransferId ?? "",
                AmountTransferred = result.AmountTransferred.ToString(),
                TxHash = result.TxHash ?? "",
                SourceNewSupply = result.SourceNewSupply.ToString(),
                TargetNewSupply = result.TargetNewSupply.ToString(),
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "TransferBetweenLayers failed");
            throw new RpcException(new Status(StatusCode.Internal, $"TransferBetweenLayers failed: {ex.Message}"));
        }
    }

    public override async Task<ExecuteLiquiditySculptingResponse> ExecuteLiquiditySculpting(
        ExecuteLiquiditySculptingRequest request, ServerCallContext context)
    {
        try
        {

            var parameters = request.Parameters.ToDictionary(kvp => kvp.Key, kvp => kvp.Value);
            var result = await _service.ExecuteLiquiditySculptingAsync(
                new Services.SculptingRequest(
                    request.TargetLayer, request.SculptingMode,
                    decimal.Parse(request.TargetVelocity), request.Currency,
                    parameters, request.LickSignature, request.LickTimestamp),
                context.CancellationToken);

            var response = new ExecuteLiquiditySculptingResponse
            {
                Success = result.Success,
                SculptingId = result.SculptingId ?? "",
                Mode = result.Mode,
                TxHash = result.TxHash ?? "",
                ErrorMessage = result.ErrorMessage ?? ""
            };

            foreach (var action in result.ActionsTaken)
            {
                response.ActionsTaken.Add(new Protos.SculptingAction
                {
                    ActionType = action.ActionType,
                    Layer = action.Layer,
                    Amount = action.Amount.ToString(),
                    Direction = action.Direction,
                    Reason = action.Reason
                });
            }

            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "ExecuteLiquiditySculpting failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ExecuteLiquiditySculpting failed: {ex.Message}"));
        }
    }

    public override async Task<GetVelocityMetricsResponse> GetVelocityMetrics(
        GetVelocityMetricsRequest request, ServerCallContext context)
    {
        try
        {

            var metrics = await _service.GetVelocityMetricsAsync(
                request.Layer, request.Currency, request.Period, context.CancellationToken);

            return new GetVelocityMetricsResponse
            {
                Success = true,
                Layer = metrics.Layer,
                CurrentVelocity = metrics.CurrentVelocity.ToString(),
                AverageVelocity = metrics.AverageVelocity.ToString(),
                PeakVelocity = metrics.PeakVelocity.ToString(),
                Period = metrics.Period,
                Timestamp = metrics.Timestamp.Ticks
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetVelocityMetrics failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetVelocityMetrics failed: {ex.Message}"));
        }
    }

    public override async Task<GetMultiplierEffectResponse> GetMultiplierEffect(
        GetMultiplierEffectRequest request, ServerCallContext context)
    {
        try
        {

            var effect = await _service.GetMultiplierEffectAsync(
                request.BaseLayer, request.TargetLayer, request.Currency, context.CancellationToken);

            return new GetMultiplierEffectResponse
            {
                Success = true,
                BaseLayer = effect.BaseLayer,
                TargetLayer = effect.TargetLayer,
                Multiplier = effect.Multiplier.ToString(),
                EffectiveSupplyExpansion = effect.EffectiveSupplyExpansion.ToString(),
                CalculatedAt = effect.CalculatedAt.Ticks
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetMultiplierEffect failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetMultiplierEffect failed: {ex.Message}"));
        }
    }

    public override async Task<ReconcileSupplyResponse> ReconcileSupply(
        ReconcileSupplyRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.ReconcileSupplyAsync(
                request.Currency, request.LickSignature, request.LickTimestamp, context.CancellationToken);

            var response = new ReconcileSupplyResponse
            {
                Success = result.Success,
                ReconciliationId = result.ReconciliationId ?? "",
                AggregateDiscrepancy = result.AggregateDiscrepancy.ToString(),
                TxHash = result.TxHash ?? "",
                ErrorMessage = result.ErrorMessage ?? ""
            };

            foreach (var lr in result.LayerResults)
            {
                response.LayerResults.Add(new Protos.LayerReconciliation
                {
                    Layer = lr.Layer,
                    ExpectedSupply = lr.ExpectedSupply.ToString(),
                    ActualSupply = lr.ActualSupply.ToString(),
                    Discrepancy = lr.Discrepancy.ToString(),
                    Reconciled = lr.Reconciled
                });
            }

            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "ReconcileSupply failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ReconcileSupply failed: {ex.Message}"));
        }
    }

    public override Task<HealthResponse> GetHealthStatus(HealthRequest request, ServerCallContext context)
    {
        return Task.FromResult(new HealthResponse
        {
            Status = "healthy",
            Version = "7.7.7",
            Module = "MoneySupply",
            ProductionReady = true,
            Timestamp = DateTime.UtcNow.Ticks
        });
    }
}
