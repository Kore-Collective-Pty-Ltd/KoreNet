using System;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Services.TreasuryCryptoPurchase
{
    public interface IKoreLiquidityExchangeAdapter
    {
        Task<decimal> GetLiquidityPoolBalanceAsync(string currency, CancellationToken ct = default);

        Task<LiquidityCreditResult> CreditLiquidityPoolAsync(
            string currency,
            decimal amount,
            string correlationId,
            CancellationToken ct = default);

        Task<MarketBuyResponse> ExecuteMarketBuyAsync(
            MarketBuyRequest request,
            CancellationToken ct = default);

        Task<ExchangeBalanceResult> GetExchangeBalanceAsync(
            string exchange,
            string asset,
            CancellationToken ct = default);
    }

    public class LiquidityCreditResult
    {
        public bool Success { get; set; }
        public decimal NewBalance { get; set; }
        public string? LedgerEntryHash { get; set; }
        public string? ErrorMessage { get; set; }
        public DateTime CreditedAt { get; set; }
    }

    public class ExchangeBalanceResult
    {
        public bool Success { get; set; }
        public string Exchange { get; set; } = string.Empty;
        public string Asset { get; set; } = string.Empty;
        public decimal Available { get; set; }
        public decimal Locked { get; set; }
        public decimal Total { get; set; }
        public string? ErrorMessage { get; set; }
    }
}
