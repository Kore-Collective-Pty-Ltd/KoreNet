using System.Globalization;
using Rtn.Module.Topology;

namespace Rtn.Module.Bridges
{
    /// <summary>One directional bridge pair offered by a provider.</summary>
    public sealed record BridgeSpec(
        string Name,          // e.g. "korebridge:ETHEREUM->SOLANA"
        string Provider,      // korebridge | btcbridge providers (thorchain, renbridge, wormhole, ...)
        string SourceChain,
        string TargetChain,
        IReadOnlySet<string> Assets,
        decimal FeePct,
        decimal MinAmount,
        decimal MaxAmount,
        decimal Liquidity,
        string Evidence       // "grpc:korebridge" | "rest:btcbridge" | "chain:<id>"
    )
    {
        public string SourceTerminal => BridgeRegistry.Terminals[SourceChain];
        public string TargetTerminal => BridgeRegistry.Terminals[TargetChain];
    }

    /// <summary>
    /// Bridge registry mirroring the estate's live bridge services:
    /// KoreBridge.Module (gRPC KoreBridgeService: ETHEREUM/SOLANA/ALGORAND/
    /// KORECHAIN lock-mint pairs) and BitcoinService.Module bridge routes
    /// (BTC&lt;-&gt;ETH via THORChain/Ren, BTC&lt;-&gt;GOLD tokenization,
    /// BTC&lt;-&gt;USD fiat gateway). Wormhole pairs are included as the
    /// env-gated external bridge the BTC service references.
    /// Pair direction/asset/amount rules live here; the topology only
    /// answers "do both endpoints share a bridge rail carrying this asset".
    /// </summary>
    public static class BridgeRegistry
    {
        public static readonly IReadOnlyDictionary<string, string> Terminals =
            new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
            {
                ["ETHEREUM"] = "ETH-CHAIN",
                ["SOLANA"] = "SOL-CHAIN",
                ["ALGORAND"] = "ALGO-CHAIN",
                ["KORECHAIN"] = "KORECHAIN-EP",
                ["BITCOIN"] = "BTC-CHAIN",
                ["GOLD"] = "GOLD-VAULT",
                ["USD_FIAT"] = "USD-FIAT-GW",
            };

        private static decimal P(string s) =>
            decimal.Parse(s, CultureInfo.InvariantCulture);

        private static BridgeSpec Kb(string src, string dst, string[] assets,
            string fee, string liq) => new(
            $"korebridge:{src}->{dst}", "korebridge", src, dst,
            new HashSet<string>(assets, StringComparer.OrdinalIgnoreCase),
            P(fee), 10m, 1000000m, P(liq),
            "grpc:korebridge");

        private static BridgeSpec Bb(string src, string dst, string[] assets,
            string fee, string min, string max, string provider) => new(
            $"btcbridge:{src}->{dst}", provider, src, dst,
            new HashSet<string>(assets, StringComparer.OrdinalIgnoreCase),
            P(fee), P(min), P(max), P(max), "rest:btcbridge");

        public static readonly IReadOnlyDictionary<string, BridgeSpec> All =
            new BridgeSpec[]
            {
                // KoreBridge advertised pairs (+reverses at symmetric fee)
                Kb("ETHEREUM", "SOLANA", new[] { "ETH", "SOL", "USDT", "USDC" }, "0.10", "10000000"),
                Kb("SOLANA", "ETHEREUM", new[] { "ETH", "SOL", "USDT", "USDC" }, "0.10", "10000000"),
                Kb("SOLANA", "ALGORAND", new[] { "SOL", "ALGO", "USDT", "USDC" }, "0.15", "5000000"),
                Kb("ALGORAND", "SOLANA", new[] { "SOL", "ALGO", "USDT", "USDC" }, "0.15", "5000000"),
                Kb("KORECHAIN", "ETHEREUM", new[] { "KORE", "ETH", "USDT", "USDC" }, "0.05", "25000000"),
                Kb("ETHEREUM", "KORECHAIN", new[] { "KORE", "ETH", "USDT", "USDC" }, "0.05", "25000000"),

                // BitcoinService.Module bridge pairs (bridgeService.js)
                Bb("BITCOIN", "ETHEREUM", new[] { "BTC" }, "0.001", "0.001", "10", "thorchain"),
                Bb("ETHEREUM", "BITCOIN", new[] { "ETH" }, "0.01", "0.01", "100", "renbridge"),
                Bb("BITCOIN", "GOLD", new[] { "BTC" }, "0.002", "0.001", "5", "gold_tokenization"),
                Bb("GOLD", "BITCOIN", new[] { "GOLD" }, "50", "1", "10000", "gold_redemption"),
                Bb("BITCOIN", "USD_FIAT", new[] { "BTC" }, "0.001", "0.001", "100", "fiat_gateway"),
                Bb("USD_FIAT", "BITCOIN", new[] { "USD" }, "10", "100", "1000000", "fiat_onramp"),

                // Wormhole (env-gated upstream)
                new("wormhole:ETHEREUM->SOLANA", "wormhole", "ETHEREUM", "SOLANA",
                    new HashSet<string>(new[] { "USDT", "USDC", "ETH" }, StringComparer.OrdinalIgnoreCase),
                    0.10m, 10m, 1000000m, 0m, "chain:wormhole"),
                new("wormhole:SOLANA->ETHEREUM", "wormhole", "SOLANA", "ETHEREUM",
                    new HashSet<string>(new[] { "USDT", "USDC", "SOL" }, StringComparer.OrdinalIgnoreCase),
                    0.10m, 10m, 1000000m, 0m, "chain:wormhole"),
            }.ToDictionary(s => s.Name);

        /// <summary>Provider rails for RailTopology: endpoints + carried assets.</summary>
        public static readonly IReadOnlyDictionary<string, (string[] Members, string[] Assets)> ProviderRails =
            new Dictionary<string, (string[], string[])>
            {
                ["KOREBRIDGE"] = (
                    new[] { "ETH-CHAIN", "SOL-CHAIN", "ALGO-CHAIN", "KORECHAIN-EP" },
                    new[] { "ETH", "SOL", "ALGO", "KORE", "USDT", "USDC", "DAI", "BONDS", "VOUCHERS" }),
                ["BTCBRIDGE"] = (
                    new[] { "BTC-CHAIN", "ETH-CHAIN", "GOLD-VAULT", "USD-FIAT-GW" },
                    new[] { "BTC", "ETH", "GOLD", "USD" }),
                ["WORMHOLE"] = (
                    new[] { "ETH-CHAIN", "SOL-CHAIN" },
                    new[] { "ETH", "SOL", "USDT", "USDC" }),
            };

        /// <summary>Register every bridge provider rail into the topology.</summary>
        public static void RegisterIntoTopology(RailTopology topology)
        {
            foreach (var (name, (members, assets)) in ProviderRails)
                topology.RegisterRail(name, assets, members);
        }

        /// <summary>All registered pairs for a chain pair (+optional asset).</summary>
        public static IReadOnlyList<BridgeSpec> Find(string srcChain, string dstChain,
            string? asset = null) => All.Values.Where(s =>
                s.SourceChain.Equals(srcChain, StringComparison.OrdinalIgnoreCase) &&
                s.TargetChain.Equals(dstChain, StringComparison.OrdinalIgnoreCase) &&
                (asset is null || s.Assets.Contains(asset))).ToList();

        /// <summary>
        /// Pair/asset/amount validation. Returns the bridge fee; throws
        /// <see cref="RtnTopologyException"/> on any rule breach.
        /// </summary>
        public static decimal Validate(BridgeSpec spec, string asset, decimal amount)
        {
            if (!spec.Assets.Contains(asset))
                throw new RtnTopologyException(
                    $"bridge {spec.Name} cannot carry {asset} (assets: {string.Join(",", spec.Assets)})");
            if (amount < spec.MinAmount)
                throw new RtnTopologyException(
                    $"bridge {spec.Name} minimum {spec.MinAmount}, got {amount}");
            if (amount > spec.MaxAmount)
                throw new RtnTopologyException(
                    $"bridge {spec.Name} maximum {spec.MaxAmount}, got {amount}");
            if (spec.Liquidity > 0 && amount > spec.Liquidity)
                throw new RtnTopologyException(
                    $"bridge {spec.Name} liquidity {spec.Liquidity} < {amount}");
            return amount * spec.FeePct / 100m;
        }

        /// <summary>Pick the cheapest valid bridge for a chain pair.</summary>
        public static (BridgeSpec Spec, decimal Fee) Route(string srcChain,
            string dstChain, string asset, decimal amount)
        {
            var candidates = Find(srcChain, dstChain, asset);
            if (candidates.Count == 0)
                throw new RtnTopologyException(
                    $"no bridge {srcChain}->{dstChain} carries {asset}");
            var priced = new List<(decimal Fee, BridgeSpec Spec)>();
            foreach (var s in candidates)
            {
                try { priced.Add((Validate(s, asset, amount), s)); }
                catch (RtnTopologyException) { }
            }
            if (priced.Count == 0)
                throw new RtnTopologyException(
                    $"no bridge {srcChain}->{dstChain} accepts {amount} {asset} within limits");
            var best = priced.OrderBy(p => p.Fee).First();
            return (best.Spec, best.Fee);
        }
    }
}
