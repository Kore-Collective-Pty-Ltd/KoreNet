using Grpc.Core;
using Microsoft.Extensions.Logging;
using FX.Module.Protos;

namespace FX.Module.Services;


    // gRPC service enhanced with omega-celestial-sovereign integration
    // Version: 7.7.7
    // Features: Cross-module visibility, DLT sync, LICK authentication

    public class FXGrpcService : Protos.FXService.FXServiceBase
{
    private readonly IFXService _service;
    private readonly ILogger<FXGrpcService> _logger;

    public FXGrpcService(IFXService service, ILogger<FXGrpcService> logger)
    {
        _service = service;
        _logger = logger;
    }

    public override async Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        try
        {

            var health = await _service.GetHealthAsync();
            return new HealthResponse
            {
                IsHealthy = health.IsHealthy,
                Version = health.Version,
                Timestamp = health.Timestamp.ToString("O")
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetHealth failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetHealth failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.GetExchangeRateResponse> GetExchangeRate(Protos.GetExchangeRateRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GetExchangeRateAsync(new Services.GetExchangeRateRequest(
                request.BaseCurrency, request.QuoteCurrency, request.RateType));
            return new Protos.GetExchangeRateResponse
            {
                Success = result.Success,
                BaseCurrency = result.BaseCurrency,
                QuoteCurrency = result.QuoteCurrency,
                BidRate = (double)result.BidRate,
                AskRate = (double)result.AskRate,
                MidRate = (double)result.MidRate,
                Spread = (double)result.Spread,
                RateType = result.RateType,
                Timestamp = result.Timestamp.ToString("O"),
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetExchangeRate failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetExchangeRate failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.ConvertCurrencyResponse> ConvertCurrency(Protos.ConvertCurrencyRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.ConvertCurrencyAsync(new Services.ConvertCurrencyRequest(
                request.FromCurrency, request.ToCurrency, (decimal)request.Amount, request.RateType));
            return new Protos.ConvertCurrencyResponse
            {
                Success = result.Success,
                FromCurrency = result.FromCurrency,
                ToCurrency = result.ToCurrency,
                OriginalAmount = (double)result.OriginalAmount,
                ConvertedAmount = (double)result.ConvertedAmount,
                ExchangeRate = (double)result.ExchangeRate,
                Fee = (double)result.Fee,
                Timestamp = result.Timestamp.ToString("O"),
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "ConvertCurrency failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ConvertCurrency failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.CreateFXOrderResponse> CreateFXOrder(Protos.CreateFXOrderRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.CreateFXOrderAsync(new Services.CreateFXOrderRequest(
                request.OrderType, request.BaseCurrency, request.QuoteCurrency, request.Side, (decimal)request.Amount,
                request.LimitRate > 0 ? (decimal?)request.LimitRate : null, request.TimeInForce,
                !string.IsNullOrEmpty(request.ExpiryDate) ? DateTime.Parse(request.ExpiryDate) : null, request.AccountId));
            return new Protos.CreateFXOrderResponse
            {
                Success = result.Success,
                OrderId = result.OrderId,
                Status = result.Status,
                CreatedAt = result.CreatedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "CreateFXOrder failed");
            throw new RpcException(new Status(StatusCode.Internal, $"CreateFXOrder failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.GetFXOrderResponse> GetFXOrder(Protos.GetFXOrderRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GetFXOrderAsync(request.OrderId);
            return new Protos.GetFXOrderResponse
            {
                Success = result.Success,
                OrderId = result.OrderId,
                OrderType = result.OrderType,
                BaseCurrency = result.BaseCurrency,
                QuoteCurrency = result.QuoteCurrency,
                Side = result.Side,
                Amount = (double)result.Amount,
                FilledAmount = (double)result.FilledAmount,
                LimitRate = result.LimitRate.HasValue ? (double)result.LimitRate.Value : 0,
                AverageRate = result.AverageRate.HasValue ? (double)result.AverageRate.Value : 0,
                Status = result.Status,
                CreatedAt = result.CreatedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetFXOrder failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetFXOrder failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.CreateHedgeResponse> CreateHedge(Protos.CreateHedgeRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.CreateHedgeAsync(new Services.CreateHedgeRequest(
                request.HedgeType, request.BaseCurrency, request.QuoteCurrency, (decimal)request.NotionalAmount,
                (decimal)request.StrikeRate, DateTime.Parse(request.MaturityDate), request.AccountId));
            return new Protos.CreateHedgeResponse
            {
                Success = result.Success,
                HedgeId = result.HedgeId,
                ContractId = result.ContractId,
                Premium = (double)result.Premium,
                CreatedAt = result.CreatedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "CreateHedge failed");
            throw new RpcException(new Status(StatusCode.Internal, $"CreateHedge failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.GetMarketDataResponse> GetMarketData(Protos.GetMarketDataRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GetMarketDataAsync(new Services.GetMarketDataRequest(request.CurrencyPair, request.DataType));
            return new Protos.GetMarketDataResponse
            {
                Success = result.Success,
                CurrencyPair = result.CurrencyPair,
                Bid = (double)result.Bid,
                Ask = (double)result.Ask,
                High24H = (double)result.High24h,
                Low24H = (double)result.Low24h,
                Volume24H = (double)result.Volume24h,
                Change24H = (double)result.Change24h,
                Timestamp = result.Timestamp.ToString("O"),
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetMarketData failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetMarketData failed: {ex.Message}"));
        }
    }
}
