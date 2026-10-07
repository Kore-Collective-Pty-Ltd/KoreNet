using System.Collections.Generic;
using System.Linq;

namespace Stablecoin.Module.Tokens
{
    /// <summary>
    /// Monetary aggregate tier a token participates in.
    /// M0 = base/reserve money (fully reserved backing held in vaults).
    /// M1 = M0 + demand-redeemable instruments in circulation (stablecoins).
    /// Excluded = asset-backed wrappers that are not part of the fiat money supply.
    /// </summary>
    public enum MonetaryTier
    {
        Excluded = 0,
        M0 = 1,
        M1 = 2
    }

    public enum TokenClass
    {
        Stablecoin,
        WrappedAsset,
        ReserveAsset
    }

    public sealed class TokenDefinition
    {
        public required string Symbol { get; init; }
        public required string Name { get; init; }
        public int Decimals { get; init; } = 18;
        public required TokenClass Class { get; init; }

        /// <summary>What the token is pegged to or backed by (e.g. "USD", "ETH", "BTC").</summary>
        public required string BackingAsset { get; init; }

        /// <summary>Settlement/issuance network. KoreChain-native unless bridged.</summary>
        public string BlockchainNetwork { get; init; } = "KoreChain";

        public MonetaryTier Tier { get; init; } = MonetaryTier.Excluded;
    }

    /// <summary>
    /// Canonical registry of KoreChain-issued tokens. These are metadata definitions only;
    /// issuance, reserves and supply are tracked at runtime by the supply service.
    /// </summary>
    public static class KoreChainTokens
    {
        public static readonly TokenDefinition KUSD = new()
        {
            Symbol = "KUSD",
            Name = "KoreChain USD Stablecoin",
            Decimals = 18,
            Class = TokenClass.Stablecoin,
            BackingAsset = "USD",
            Tier = MonetaryTier.M1
        };

        public static readonly TokenDefinition KETH = new()
        {
            Symbol = "KETH",
            Name = "KoreChain Wrapped Ether",
            Decimals = 18,
            Class = TokenClass.WrappedAsset,
            BackingAsset = "ETH",
            Tier = MonetaryTier.Excluded
        };

        public static readonly TokenDefinition KBTC = new()
        {
            Symbol = "KBTC",
            Name = "KoreChain Wrapped Bitcoin",
            Decimals = 8,
            Class = TokenClass.WrappedAsset,
            BackingAsset = "BTC",
            Tier = MonetaryTier.Excluded
        };

        public static readonly IReadOnlyDictionary<string, TokenDefinition> All =
            new[] { KUSD, KETH, KBTC }.ToDictionary(t => t.Symbol);

        public static bool TryGet(string symbol, out TokenDefinition? token) =>
            All.TryGetValue(symbol, out token);
    }
}
