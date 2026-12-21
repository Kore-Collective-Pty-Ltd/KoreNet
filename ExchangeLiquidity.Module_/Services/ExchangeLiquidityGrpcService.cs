using Grpc.Core;
using ExchangeLiquidity.Module.Protos;
using Microsoft.Extensions.Logging;

namespace ExchangeLiquidity.Module.Services;

public class ExchangeLiquidityGrpcService : Protos.ExchangeLiquidityService.ExchangeLiquidityServiceBase
{
    private readonly IExchangeLiquidityService _service;
    private readonly ILogger<ExchangeLiquidityGrpcService> _logger;

    public ExchangeLiquidityGrpcService(
        IExchangeLiquidityService service,
        ILogger<ExchangeLiquidityGrpcService> logger)
    {
        _service = service;
        _logger = logger;
    }

    public override async Task<GetKrakenBalanceResponse> GetKrakenBalance(
        GetKrakenBalanceRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.GetKrakenBalanceAsync(request.Asset, context.CancellationToken);
            return new GetKrakenBalanceResponse
            {
                Success = result.Success,
                Asset = result.Asset,
                AvailableBalance = result.AvailableBalance.ToString(),
                LockedBalance = result.LockedBalance.ToString(),
                TotalBalance = result.TotalBalance.ToString(),
                Timestamp = result.Timestamp.Ticks,
                ErrorMessage = result.ErrorMessage ?? ""
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetKrakenBalance failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetKrakenBalance failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.PlaceKrakenOrderResponse> PlaceKrakenOrder(
        Protos.PlaceKrakenOrderRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.PlaceKrakenOrderAsync(
                new Services.PlaceKrakenOrderRequest(
                    request.BaseAsset, request.QuoteAsset, request.Side, request.OrderType,
                    decimal.Parse(request.Volume),
                    string.IsNullOrEmpty(request.Price) ? null : decimal.Parse(request.Price),
                    request.ClientOrderId, request.LickSignature, request.LickTimestamp),
                context.CancellationToken);
            return new PlaceKrakenOrderResponse
            {
                Success = result.Success,
                OrderId = result.OrderId ?? "",
                OrderLinkId = result.OrderLinkId ?? "",
                Status = result.Status,
                FilledQuantity = result.FilledQuantity.ToString(),
                AveragePrice = result.AveragePrice.ToString(),
                ErrorMessage = result.ErrorMessage ?? ""
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "PlaceKrakenOrder failed");
            throw new RpcException(new Status(StatusCode.Internal, $"PlaceKrakenOrder failed: {ex.Message}"));
        }
    }

    public override async Task<GetKrakenOrderStatusResponse> GetKrakenOrderStatus(
        GetKrakenOrderStatusRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.GetKrakenOrderStatusAsync(request.OrderId, context.CancellationToken);
            return new GetKrakenOrderStatusResponse
            {
                Success = result.Success,
                OrderId = result.OrderId ?? "",
                Status = result.Status,
                FilledQuantity = result.FilledQuantity.ToString(),
                RemainingQuantity = result.RemainingQuantity.ToString(),
                AveragePrice = result.AveragePrice.ToString(),
                UpdatedAt = result.UpdatedAt.Ticks,
                ErrorMessage = result.ErrorMessage ?? ""
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetKrakenOrderStatus failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetKrakenOrderStatus failed: {ex.Message}"));
        }
    }

    public override async Task<GetKrakenWithdrawalStatusResponse> GetKrakenWithdrawalStatus(
        GetKrakenWithdrawalStatusRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.GetKrakenWithdrawalStatusAsync(
                request.Asset, request.WithdrawalReference, context.CancellationToken);
            return new GetKrakenWithdrawalStatusResponse
            {
                Success = result.Success,
                WithdrawalReference = result.WithdrawalReference,
                Status = result.Status,
                TxHash = result.TxHash ?? "",
                Amount = result.Amount.ToString(),
                Fee = result.Fee.ToString(),
                UpdatedAt = result.UpdatedAt.Ticks,
                ErrorMessage = result.ErrorMessage ?? ""
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetKrakenWithdrawalStatus failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetKrakenWithdrawalStatus failed: {ex.Message}"));
        }
    }

    public override async Task<GetKrakenWithdrawalMethodsResponse> GetKrakenWithdrawalMethods(
        GetKrakenWithdrawalMethodsRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.GetKrakenWithdrawalMethodsAsync(
                request.Asset, request.Network, context.CancellationToken);
            var response = new GetKrakenWithdrawalMethodsResponse
            {
                Success = result.Success,
                SelectedMethod = result.SelectedMethod ?? "",
                ErrorMessage = result.ErrorMessage ?? ""
            };
            foreach (var m in result.Methods)
            {
                response.Methods.Add(new KrakenWithdrawalMethod
                {
                    Asset = m.Asset,
                    Method = m.Method,
                    Network = m.Network,
                    MinimumAmount = m.MinimumAmount.ToString(),
                    Fee = m.Fee.ToString()
                });
            }
            return response;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetKrakenWithdrawalMethods failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetKrakenWithdrawalMethods failed: {ex.Message}"));
        }
    }

    public override async Task<WithdrawFromKrakenResponse> WithdrawFromKraken(
        WithdrawFromKrakenRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.WithdrawFromKrakenAsync(
                new Services.WithdrawRequest(
                    request.Asset, decimal.Parse(request.Amount),
                    request.DestinationAddress, request.Network,
                    request.LickSignature, request.LickTimestamp),
                context.CancellationToken);

            return new WithdrawFromKrakenResponse
            {
                Success = result.Success,
                WithdrawalId = result.WithdrawalId ?? "",
                TxHash = result.TxHash ?? "",
                AmountWithdrawn = result.AmountWithdrawn.ToString(),
                Fee = result.Fee.ToString(),
                Status = result.Status,
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "WithdrawFromKraken failed");
            throw new RpcException(new Status(StatusCode.Internal, $"WithdrawFromKraken failed: {ex.Message}"));
        }
    }

    public override async Task<GetKrakenLedgerResponse> GetKrakenLedger(
        GetKrakenLedgerRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GetKrakenLedgerAsync(
                request.Asset, request.LedgerType, request.Limit, context.CancellationToken);

            var response = new GetKrakenLedgerResponse
            {
                Success = result.Success,
                TotalCount = result.TotalCount,
                ErrorMessage = result.ErrorMessage ?? ""
            };

            foreach (var entry in result.Entries)
            {
                response.Entries.Add(new KrakenLedgerEntry
                {
                    EntryId = entry.EntryId,
                    Asset = entry.Asset,
                    Amount = entry.Amount.ToString(),
                    Fee = entry.Fee.ToString(),
                    Balance = entry.Balance.ToString(),
                    EntryType = entry.EntryType,
                    Timestamp = entry.Timestamp.Ticks
                });
            }

            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetKrakenLedger failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetKrakenLedger failed: {ex.Message}"));
        }
    }

    public override async Task<GetBybitBalanceResponse> GetBybitBalance(
        GetBybitBalanceRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GetBybitBalanceAsync(request.Coin, request.AccountType, context.CancellationToken);
            return new GetBybitBalanceResponse
            {
                Success = result.Success,
                Coin = result.Asset,
                AvailableBalance = result.AvailableBalance.ToString(),
                WalletBalance = result.TotalBalance.ToString(),
                UnrealizedPnl = "0",
                Timestamp = result.Timestamp.Ticks,
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetBybitBalance failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetBybitBalance failed: {ex.Message}"));
        }
    }

    public override async Task<PlaceBybitOrderResponse> PlaceBybitOrder(
        PlaceBybitOrderRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.PlaceBybitOrderAsync(
                new Services.PlaceOrderRequest(
                    request.Symbol, request.Side, request.OrderType,
                    decimal.Parse(request.Quantity),
                    string.IsNullOrEmpty(request.Price) ? 0 : decimal.Parse(request.Price),
                    request.TimeInForce, request.LickSignature, request.LickTimestamp),
                context.CancellationToken);

            return new PlaceBybitOrderResponse
            {
                Success = result.Success,
                OrderId = result.OrderId ?? "",
                OrderLinkId = result.OrderLinkId ?? "",
                Status = result.Status,
                FilledQuantity = result.FilledQuantity.ToString(),
                AveragePrice = result.AveragePrice.ToString(),
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "PlaceBybitOrder failed");
            throw new RpcException(new Status(StatusCode.Internal, $"PlaceBybitOrder failed: {ex.Message}"));
        }
    }

    public override async Task<GetBybitOrderStatusResponse> GetBybitOrderStatus(
        GetBybitOrderStatusRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GetBybitOrderStatusAsync(
                request.OrderId, request.Symbol, context.CancellationToken);

            return new GetBybitOrderStatusResponse
            {
                Success = result.Success,
                OrderId = result.OrderId ?? "",
                Status = result.Status,
                FilledQuantity = result.FilledQuantity.ToString(),
                RemainingQuantity = result.RemainingQuantity.ToString(),
                AveragePrice = result.AveragePrice.ToString(),
                UpdatedAt = result.UpdatedAt.Ticks,
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetBybitOrderStatus failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetBybitOrderStatus failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.TokenizeLiquidityResponse> TokenizeLiquidity(
        Protos.TokenizeLiquidityRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.TokenizeLiquidityAsync(
                new Services.TokenizeLiquidityRequest(
                    request.SourceAsset, decimal.Parse(request.Amount),
                    request.TokenName, request.VaultId,
                    request.LickSignature, request.LickTimestamp),
                context.CancellationToken);

            return new Protos.TokenizeLiquidityResponse
            {
                Success = result.Success,
                TokenId = result.TokenId ?? "",
                TokenAddress = result.TokenAddress ?? "",
                AmountTokenized = result.AmountTokenized.ToString(),
                TxHash = result.TxHash ?? "",
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "TokenizeLiquidity failed");
            throw new RpcException(new Status(StatusCode.Internal, $"TokenizeLiquidity failed: {ex.Message}"));
        }
    }

    public override async Task<SwapTokenizedLiquidityResponse> SwapTokenizedLiquidity(
        SwapTokenizedLiquidityRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.SwapTokenizedLiquidityAsync(
                new Services.SwapTokenizedRequest(
                    request.SourceTokenId, request.SourceAsset, request.TargetAsset,
                    decimal.Parse(request.Amount),
                    decimal.Parse(request.SlippageTolerance),
                    request.LickSignature, request.LickTimestamp),
                context.CancellationToken);

            return new SwapTokenizedLiquidityResponse
            {
                Success = result.Success,
                SwapId = result.SwapId ?? "",
                AmountIn = result.AmountIn.ToString(),
                AmountOut = result.AmountOut.ToString(),
                EffectiveRate = result.EffectiveRate.ToString(),
                TxHash = result.TxHash ?? "",
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "SwapTokenizedLiquidity failed");
            throw new RpcException(new Status(StatusCode.Internal, $"SwapTokenizedLiquidity failed: {ex.Message}"));
        }
    }

    public override async Task<ConvertTokenizedWalletResponse> ConvertTokenizedWallet(
        ConvertTokenizedWalletRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.ConvertTokenizedWalletAsync(
                new Services.ConvertWalletRequest(
                    request.WalletId, request.SourceCoin, request.TargetCoin,
                    decimal.Parse(request.Amount),
                    request.LickSignature, request.LickTimestamp),
                context.CancellationToken);

            return new ConvertTokenizedWalletResponse
            {
                Success = result.Success,
                ConversionId = result.ConversionId ?? "",
                AmountConverted = result.AmountConverted.ToString(),
                TargetAmount = result.TargetAmount.ToString(),
                EffectiveRate = result.EffectiveRate.ToString(),
                TxHash = result.TxHash ?? "",
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "ConvertTokenizedWallet failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ConvertTokenizedWallet failed: {ex.Message}"));
        }
    }

    public override async Task<FulfillUsdtOrderResponse> FulfillUsdtOrder(
        FulfillUsdtOrderRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.FulfillUsdtOrderAsync(
                new Services.FulfillUsdtRequest(
                    request.OrderId, decimal.Parse(request.Amount),
                    request.DestinationAddress, request.Network,
                    request.SourceExchange, request.LickSignature, request.LickTimestamp),
                context.CancellationToken);

            return new FulfillUsdtOrderResponse
            {
                Success = result.Success,
                FulfillmentId = result.FulfillmentId ?? "",
                AmountFulfilled = result.AmountFulfilled.ToString(),
                TxHash = result.TxHash ?? "",
                SourceExchange = result.SourceExchange,
                Fee = result.Fee.ToString(),
                Status = result.Status,
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "FulfillUsdtOrder failed");
            throw new RpcException(new Status(StatusCode.Internal, $"FulfillUsdtOrder failed: {ex.Message}"));
        }
    }

    public override async Task<FulfillBtcOrderResponse> FulfillBtcOrder(
        FulfillBtcOrderRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.FulfillBtcOrderAsync(
                new Services.FulfillBtcRequest(
                    request.OrderId, decimal.Parse(request.Amount),
                    request.DestinationAddress, request.SourceExchange,
                    request.Priority, request.LickSignature, request.LickTimestamp),
                context.CancellationToken);

            return new FulfillBtcOrderResponse
            {
                Success = result.Success,
                FulfillmentId = result.FulfillmentId ?? "",
                AmountFulfilled = result.AmountFulfilled.ToString(),
                TxHash = result.TxHash ?? "",
                SourceExchange = result.SourceExchange,
                Fee = result.Fee.ToString(),
                ConfirmationsRequired = result.ConfirmationsRequired?.ToString() ?? "6",
                Status = result.Status,
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "FulfillBtcOrder failed");
            throw new RpcException(new Status(StatusCode.Internal, $"FulfillBtcOrder failed: {ex.Message}"));
        }
    }

    public override async Task<FulfillEthOrderResponse> FulfillEthOrder(
        FulfillEthOrderRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.FulfillEthOrderAsync(
                new Services.FulfillEthRequest(
                    request.OrderId, decimal.Parse(request.Amount),
                    request.DestinationAddress, request.Network,
                    request.SourceExchange, request.LickSignature, request.LickTimestamp),
                context.CancellationToken);
            return new FulfillEthOrderResponse
            {
                Success = result.Success,
                FulfillmentId = result.FulfillmentId ?? "",
                AmountFulfilled = result.AmountFulfilled.ToString(),
                TxHash = result.TxHash ?? "",
                SourceExchange = result.SourceExchange,
                Fee = result.Fee.ToString(),
                ConfirmationsRequired = result.ConfirmationsRequired?.ToString() ?? "12",
                Status = result.Status,
                ErrorMessage = result.ErrorMessage ?? ""
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "FulfillEthOrder failed");
            throw new RpcException(new Status(StatusCode.Internal, $"FulfillEthOrder failed: {ex.Message}"));
        }
    }

    public override async Task<GetExchangeRatesResponse> GetExchangeRates(
        GetExchangeRatesRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GetExchangeRatesAsync(
                request.BaseAsset, request.QuoteAsset,
                request.Exchanges.ToList(), context.CancellationToken);

            var response = new GetExchangeRatesResponse
            {
                Success = result.Success,
                BestBid = result.BestBid.ToString(),
                BestAsk = result.BestAsk.ToString(),
                BestExchange = result.BestExchange,
                Timestamp = result.Timestamp.Ticks
            };

            foreach (var rate in result.Rates)
            {
                response.Rates.Add(new Protos.ExchangeRate
                {
                    Exchange = rate.Exchange,
                    Bid = rate.Bid.ToString(),
                    Ask = rate.Ask.ToString(),
                    Last = rate.Last.ToString(),
                    Volume24H = rate.Volume24h.ToString(),
                    Timestamp = rate.Timestamp.Ticks
                });
            }

            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetExchangeRates failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetExchangeRates failed: {ex.Message}"));
        }
    }

    public override async Task<GetLiquidityStatusResponse> GetLiquidityStatus(
        GetLiquidityStatusRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GetLiquidityStatusAsync(request.Asset, context.CancellationToken);

            var response = new GetLiquidityStatusResponse
            {
                Success = result.Success,
                Asset = result.Asset,
                TotalAvailable = result.TotalAvailable.ToString(),
                TokenizedLiquidity = result.TokenizedLiquidity.ToString(),
                Timestamp = result.Timestamp.Ticks
            };

            foreach (var bal in result.ExchangeBalances)
            {
                response.ExchangeBalances.Add(new Protos.ExchangeBalance
                {
                    Exchange = bal.Exchange,
                    Available = bal.Available.ToString(),
                    Locked = bal.Locked.ToString()
                });
            }

            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetLiquidityStatus failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetLiquidityStatus failed: {ex.Message}"));
        }
    }

    public override Task<HealthResponse> GetHealthStatus(HealthRequest request, ServerCallContext context)
    {
        return Task.FromResult(new HealthResponse
        {
            Status = "healthy",
            Version = "7.7.7",
            Module = "ExchangeLiquidity",
            ProductionReady = true,
            Timestamp = DateTime.UtcNow.Ticks
        });
    }
}
