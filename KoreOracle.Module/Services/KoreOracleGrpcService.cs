using Grpc.Core;
using KoreOracle.Module;
using Microsoft.Extensions.Logging;

namespace KoreOracle.Module.Services;

public class KoreOracleGrpcService : KoreOracle.Module.KoreOracleService.KoreOracleServiceBase
{
    private readonly IKoreOracleService _service;
    private readonly ILogger<KoreOracleGrpcService> _logger;

    public KoreOracleGrpcService(IKoreOracleService service, ILogger<KoreOracleGrpcService> logger)
    {
        _service = service;
        _logger = logger;
    }

    public override async Task<PriceFeedResponse> GetPriceFeed(GetPriceFeedRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GetPriceFeedAsync(request.AssetPair);
            var response = new PriceFeedResponse { Success = result.Success, AssetPair = result.AssetPair, Price = (double)result.Price, Volume24H = (double)result.Volume24h, Change24H = (double)result.Change24h, ChangePercent24H = result.ChangePercent24h, Source = result.Source, Timestamp = result.Timestamp.ToString("O") };
            foreach (var kvp in result.AdditionalPrices) response.AdditionalPrices[kvp.Key] = (double)kvp.Value;
            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetPriceFeed failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetPriceFeed failed: {ex.Message}"));
        }
    }

    public override async Task<PriceFeedResponse> GetMultiplePriceFeeds(GetMultiplePriceFeedsRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GetMultiplePriceFeedsAsync(request.AssetPairs.ToArray());
            var response = new PriceFeedResponse { Success = result.Success, AssetPair = result.AssetPair, Price = (double)result.Price, Volume24H = (double)result.Volume24h, Change24H = (double)result.Change24h, ChangePercent24H = result.ChangePercent24h, Source = result.Source, Timestamp = result.Timestamp.ToString("O") };
            foreach (var kvp in result.AdditionalPrices) response.AdditionalPrices[kvp.Key] = (double)kvp.Value;
            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetMultiplePriceFeeds failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetMultiplePriceFeeds failed: {ex.Message}"));
        }
    }

    public override async Task<PriceFeedResponse> GetHistoricalPrice(GetHistoricalPriceRequest request, ServerCallContext context)
    {
        try
        {

            var timestamp = DateTime.TryParse(request.Timestamp, out var ts) ? ts : DateTime.UtcNow.AddDays(-1);
            var result = await _service.GetHistoricalPriceAsync(request.AssetPair, timestamp);
            var response = new PriceFeedResponse { Success = result.Success, AssetPair = result.AssetPair, Price = (double)result.Price, Volume24H = (double)result.Volume24h, Change24H = (double)result.Change24h, ChangePercent24H = result.ChangePercent24h, Source = result.Source, Timestamp = result.Timestamp.ToString("O") };
            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetHistoricalPrice failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetHistoricalPrice failed: {ex.Message}"));
        }
    }

    public override async Task<ExchangeRateResponse> GetExchangeRate(GetExchangeRateRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GetExchangeRateAsync(request.FromCurrency, request.ToCurrency);
            var response = new ExchangeRateResponse { Success = result.Success, FromCurrency = result.FromCurrency, ToCurrency = result.ToCurrency, Rate = (double)result.Rate, InverseRate = (double)result.InverseRate, Source = result.Source, Timestamp = result.Timestamp.ToString("O") };
            foreach (var kvp in result.CrossRates) response.CrossRates[kvp.Key] = (double)kvp.Value;
            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetExchangeRate failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetExchangeRate failed: {ex.Message}"));
        }
    }

    public override async Task<ExchangeRateResponse> GetCrossRate(GetCrossRateRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GetCrossRateAsync(request.BaseCurrency, request.TargetCurrencies.ToArray());
            var response = new ExchangeRateResponse { Success = result.Success, FromCurrency = result.FromCurrency, ToCurrency = result.ToCurrency, Rate = (double)result.Rate, InverseRate = (double)result.InverseRate, Source = result.Source, Timestamp = result.Timestamp.ToString("O") };
            foreach (var kvp in result.CrossRates) response.CrossRates[kvp.Key] = (double)kvp.Value;
            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetCrossRate failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetCrossRate failed: {ex.Message}"));
        }
    }

    public override async Task<MarketDataResponse> GetMarketData(GetMarketDataRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GetMarketDataAsync(request.Symbol);
            return new MarketDataResponse { Success = result.Success, Symbol = result.Symbol, Open = (double)result.Open, High = (double)result.High, Low = (double)result.Low, Close = (double)result.Close, Volume = (double)result.Volume, MarketCap = (double)result.MarketCap, CirculatingSupply = (double)result.CirculatingSupply, Source = result.Source, Timestamp = result.Timestamp.ToString("O") };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetMarketData failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetMarketData failed: {ex.Message}"));
        }
    }

    public override async Task<MarketDataResponse> GetMarketSummary(GetMarketSummaryRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GetMarketSummaryAsync(request.Symbols.ToArray());
            return new MarketDataResponse { Success = result.Success, Symbol = result.Symbol, Open = (double)result.Open, High = (double)result.High, Low = (double)result.Low, Close = (double)result.Close, Volume = (double)result.Volume, MarketCap = (double)result.MarketCap, CirculatingSupply = (double)result.CirculatingSupply, Source = result.Source, Timestamp = result.Timestamp.ToString("O") };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetMarketSummary failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetMarketSummary failed: {ex.Message}"));
        }
    }

    public override async Task<BlockchainDataResponse> GetBlockchainData(GetBlockchainDataRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GetBlockchainDataAsync(request.Network, request.DataType);
            var response = new BlockchainDataResponse { Success = result.Success, Network = result.Network, DataType = result.DataType, Value = (double)result.Value, Unit = result.Unit, BlockNumber = result.BlockNumber, Source = result.Source, Timestamp = result.Timestamp.ToString("O") };
            foreach (var kvp in result.AdditionalData) response.AdditionalData[kvp.Key] = kvp.Value?.ToString() ?? "";
            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetBlockchainData failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetBlockchainData failed: {ex.Message}"));
        }
    }

    public override async Task<BlockchainDataResponse> GetGasPrice(GetGasPriceRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GetGasPriceAsync(request.Network);
            var response = new BlockchainDataResponse { Success = result.Success, Network = result.Network, DataType = result.DataType, Value = (double)result.Value, Unit = result.Unit, BlockNumber = result.BlockNumber, Source = result.Source, Timestamp = result.Timestamp.ToString("O") };
            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetGasPrice failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetGasPrice failed: {ex.Message}"));
        }
    }

    public override async Task<VerificationResponse> VerifyDataIntegrity(VerifyDataIntegrityRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.VerifyDataIntegrityAsync(request.DataId, request.ExpectedHash);
            var response = new VerificationResponse { Success = result.Success, DataId = result.DataId, IsValid = result.IsValid, ActualHash = result.ActualHash, ExpectedHash = result.ExpectedHash, VerifiedAt = result.VerifiedAt.ToString("O") };
            response.Sources.AddRange(result.Sources);
            foreach (var kvp in result.ProvenanceData) response.ProvenanceData[kvp.Key] = kvp.Value?.ToString() ?? "";
            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "VerifyDataIntegrity failed");
            throw new RpcException(new Status(StatusCode.Internal, $"VerifyDataIntegrity failed: {ex.Message}"));
        }
    }

    public override async Task<VerificationResponse> GetDataProvenance(GetDataProvenanceRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GetDataProvenanceAsync(request.DataId);
            var response = new VerificationResponse { Success = result.Success, DataId = result.DataId, IsValid = result.IsValid, ActualHash = result.ActualHash, ExpectedHash = result.ExpectedHash, VerifiedAt = result.VerifiedAt.ToString("O") };
            response.Sources.AddRange(result.Sources);
            foreach (var kvp in result.ProvenanceData) response.ProvenanceData[kvp.Key] = kvp.Value?.ToString() ?? "";
            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetDataProvenance failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetDataProvenance failed: {ex.Message}"));
        }
    }

    public override async Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        try
        {

            var health = await _service.GetHealthAsync();
            return new HealthResponse { IsHealthy = health.IsHealthy, Version = health.Version, Timestamp = health.Timestamp.ToString("O") };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetHealth failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetHealth failed: {ex.Message}"));
        }
    }
}
