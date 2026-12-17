using KoreNet.Liquidity.Oracle.Models;

namespace KoreNet.Liquidity.Oracle.Adapters;

public interface ILiquidityAdapter
{
    string Source { get; }
    Task<LiquidityPosition> FetchAsync(string net, string asset, CancellationToken ct = default);
}
