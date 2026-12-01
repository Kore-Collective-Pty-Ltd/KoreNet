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
                // chains
                ["ETHEREUM"] = "ETH-CHAIN",
                ["SOLANA"] = "SOL-CHAIN",
                ["ALGORAND"] = "ALGO-CHAIN",
                ["KORECHAIN"] = "KORECHAIN-EP",
                ["BITCOIN"] = "BTC-CHAIN",
                ["AVALANCHE"] = "AVAX-CHAIN",
                ["ARBITRUM"] = "ARB-CHAIN",
                ["BSC"] = "BSC-CHAIN",
                ["POLYGON"] = "POLYGON-CHAIN",
                ["TRON"] = "TRON-CHAIN",
                // off-chain / fiat anchors
                ["GOLD"] = "GOLD-VAULT",
                ["USD_FIAT"] = "USD-FIAT-GW",
                ["SWIFT_NET"] = "SWIFT-NET",
                // KoreSafe / Vale corridor endpoints
                ["VALE"] = "VALE-HUB",
                ["OVEX"] = "OVEX-GW",
                ["OKX"] = "OKX-GW",
                ["WISE"] = "WISE-GW",
                ["KORESAFE"] = "KORESAFE-GW",
                // Vale banking-bridge member banks (global_mesh.json)
                ["CITIBANK"] = "CITI-GW",
                ["CAPITEC"] = "CAPITEC-GW",
                ["JPMORGAN"] = "JPM-GW",
                ["BANK_OF_CHINA"] = "BOC-GW",
                // ledger-bridge endpoints
                ["LEDGER_CORE"] = "LEDGER-CORE",
                ["JPM_LEDGER"] = "JPM-LEDGER",
                ["BALKC_LEDGER"] = "BALKC-LEDGER",
                ["KOREVAULT_LEDGER"] = "KOREVAULT-LEDGER",
                ["KORELEDGER"] = "KORELEDGER-EP",
                ["LEDGER_TRUTH"] = "LEDGER-TRUTH",
                // LifeBridge (life-os / life-orchestrator)
                ["LIFE_OS"] = "LIFE-OS",
                // continental edge-bank mesh (edge-*-bank-* deployments)
                ["CONTINENTAL_HUB"] = "CONTINENTAL-HUB",
                ["EDGE_AFRIBANK_ZA"] = "EDGE-AFRIBANK-ZA",
                ["EDGE_NEDBANK_ZA"] = "EDGE-NED-ZA",
                ["EDGE_STANDARDBANK_ZA"] = "EDGE-STD-ZA",
                ["EDGE_TYMEBANK_ZA"] = "EDGE-TYME-ZA",
                ["EDGE_UBANK_ZA"] = "EDGE-UBANK-ZA",
                ["EDGE_BOU_UG"] = "EDGE-BOU-UG",
                ["EDGE_CITI_UG"] = "EDGE-CITI-UG",
                ["EDGE_CITI_US"] = "EDGE-CITI-US",
                ["EDGE_BOA_US"] = "EDGE-BOA-US",
                ["EDGE_TD_CA"] = "EDGE-TD-CA",
                ["EDGE_DEUTSCHE_EU"] = "EDGE-DEU-EU",
                ["EDGE_RABOBANK_EU"] = "EDGE-RABO-EU",
                ["EDGE_CBA_AU"] = "EDGE-CBA-AU",
                ["EDGE_BOC_CN"] = "EDGE-BOC-CN",
                ["EDGE_METRO_SEA"] = "EDGE-METRO-SEA",
                // bank supernodes — every railsync.bank_agent_node BIC gets a
                // Vale-reachable terminal (sa-bank-supernode-wiring.v1.yaml)
                ["BANK_ABSAZAJJ"] = "SN-ABSAZAJJ",
                ["BANK_AFRCZAJJ"] = "SN-AFRCZAJJ",
                ["BANK_BIDBZAJJ"] = "SN-BIDBZAJJ",
                ["BANK_CABLZAJJ"] = "SN-CABLZAJJ",
                ["BANK_CITIUS33"] = "SN-CITIUS33",
                ["BANK_FIRNZAJJ"] = "SN-FIRNZAJJ",
                ["BANK_GSLTUS33"] = "SN-GSLTUS33",
                ["BANK_IVESZAJJ"] = "SN-IVESZAJJ",
                ["BANK_ITHLZAJJ"] = "SN-ITHLZAJJ",
                ["BANK_NEDSZAJJ"] = "SN-NEDSZAJJ",
                ["BANK_RMBSZAJJ"] = "SN-RMBSZAJJ",
                ["BANK_SARBZAJP"] = "SN-SARBZAJP",
                ["BANK_SBZAZAJJ"] = "SN-SBZAZAJJ",
                ["BANK_TYMEZAJJ"] = "SN-TYMEZAJJ",
                ["BANK_ZERBZAJJ"] = "SN-ZERBZAJJ",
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

        private static readonly string[] FiatMesh =
            { "USD", "EUR", "ZAR", "GBP", "AUD", "CAD", "CNY", "UGX", "JPY",
              "USDT", "USDC" };

        /// <summary>Every railsync.bank_agent_node BIC — a Vale liquidity
        /// corridor per registered bank supernode. Registry-sourced; adding a
        /// BIC to the fleet registry also requires adding it here.</summary>
        private static readonly string[] ValeBankSupernodes =
        {
            "BANK_ABSAZAJJ", "BANK_AFRCZAJJ", "BANK_BIDBZAJJ", "BANK_CABLZAJJ",
            "BANK_CITIUS33", "BANK_FIRNZAJJ", "BANK_GSLTUS33", "BANK_IVESZAJJ",
            "BANK_ITHLZAJJ", "BANK_NEDSZAJJ", "BANK_RMBSZAJJ", "BANK_SARBZAJP",
            "BANK_SBZAZAJJ", "BANK_CBZAZAJJ", "BANK_TYMEZAJJ", "BANK_ZERMZAJJ", "BANK_ZERBZAJJ",
        };

        /// <summary>Continental edge terminals shared by the continental hub
        /// and the Vale liquidity mesh.</summary>
        private static readonly string[] ContinentalEdges =
        {
            "EDGE_AFRIBANK_ZA", "EDGE_NEDBANK_ZA", "EDGE_STANDARDBANK_ZA",
            "EDGE_TYMEBANK_ZA", "EDGE_UBANK_ZA", "EDGE_BOU_UG", "EDGE_CITI_UG",
            "EDGE_CITI_US", "EDGE_BOA_US", "EDGE_TD_CA", "EDGE_DEUTSCHE_EU",
            "EDGE_RABOBANK_EU", "EDGE_CBA_AU", "EDGE_BOC_CN", "EDGE_METRO_SEA",
        };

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
            }
            .Concat(KoreNetChainPairSpecs())
            .Concat(KoreSafeSpecs())
            .Concat(ValeBridgeSpecs())
            .Concat(SwiftBridgeSpecs())
            .Concat(LifeBridgeSpecs())
            .Concat(LedgerBridgeSpecs())
            .Concat(ContinentalSpecs())
            .ToDictionary(s => s.Name);

        private static HashSet<string> S(params string[] assets) =>
            new(assets, StringComparer.OrdinalIgnoreCase);

        private static BridgeSpec X(string provider, string src, string dst,
            string[] assets, string fee, string min, string max, string liq,
            string evidence) => new(
            $"{provider}:{src}->{dst}", provider, src, dst,
            S(assets), P(fee), P(min), P(max), P(liq), evidence);

        /// <summary>korenet-bridges namespace: eleven deployed bidirectional
        /// chain-pair bridges (k8s workload inventory).</summary>
        private static IEnumerable<BridgeSpec> KoreNetChainPairSpecs()
        {
            var native = new Dictionary<string, string[]>(StringComparer.OrdinalIgnoreCase)
            {
                ["BITCOIN"] = new[] { "BTC" },
                ["ETHEREUM"] = new[] { "ETH", "USDT", "USDC" },
                ["BSC"] = new[] { "BNB", "USDT", "USDC" },
                ["POLYGON"] = new[] { "MATIC", "USDT", "USDC" },
                ["TRON"] = new[] { "TRX", "USDT" },
                ["AVALANCHE"] = new[] { "AVAX", "USDT", "USDC" },
                ["ARBITRUM"] = new[] { "ETH", "USDT", "USDC" },
            };
            var pairs = new (string A, string B)[]
            {
                ("AVALANCHE", "ARBITRUM"), ("BITCOIN", "BSC"),
                ("BITCOIN", "ETHEREUM"), ("BITCOIN", "TRON"),
                ("BSC", "POLYGON"), ("ETHEREUM", "ARBITRUM"),
                ("ETHEREUM", "AVALANCHE"), ("ETHEREUM", "BSC"),
                ("ETHEREUM", "POLYGON"), ("ETHEREUM", "TRON"),
                ("POLYGON", "AVALANCHE"),
            };
            foreach (var (a, b) in pairs)
                foreach (var (s, d) in new[] { (a, b), (b, a) })
                    yield return X("korenet-bridges", s, d,
                        native[s].Concat(native[d]).Concat(new[] { "USDT", "USDC" })
                                 .Distinct().ToArray(),
                        "0.08", "10", "5000000", "15000000",
                        "rest:korenet-bridges");
        }

        /// <summary>koresafe-wallets: OKX/OVEX/Wise corridor legs into Vale.</summary>
        private static IEnumerable<BridgeSpec> KoreSafeSpecs()
        {
            var eps = new[] { "OKX", "OVEX", "WISE", "VALE" };
            foreach (var a in eps)
                foreach (var b in eps.Where(x => x != a))
                    yield return X("koresafe-vale", a, b,
                        new[] { "USDT", "USDC", "USD", "ZAR", "BTC", "ETH" },
                        "0.05", "1", "2000000", "0", "rest:koresafe");
        }

        /// <summary>Vale banking bridge: Citibank, Capitec, JPMorgan,
        /// Bank of China over SWIFT/SEPA/Fedwire (global_mesh.json), plus a
        /// VALE&lt;-&gt;node corridor for every registered bank supernode and
        /// every continental edge — Vale is the fleet liquidity hub, all
        /// nodes and supernodes bridge through it.</summary>
        private static IEnumerable<BridgeSpec> ValeBridgeSpecs()
        {
            var assets = new[] { "USD", "EUR", "ZAR", "GBP", "SZL", "USDT",
                                 "USDC", "BTC", "ETH", "KORE" };
            var eps = new[] { "VALE", "CITIBANK", "CAPITEC", "JPMORGAN", "BANK_OF_CHINA" };
            foreach (var a in eps)
                foreach (var b in eps.Where(x => x != a))
                    yield return X("valebridge", a, b, assets,
                        "0.03", "1", "10000000", "0", "rest:valebridge");
            // hub-spoke liquidity: VALE <-> every registered supernode + edge
            foreach (var n in ValeBankSupernodes.Concat(ContinentalEdges))
            {
                yield return X("valebridge", "VALE", n, assets,
                    "0.03", "1", "10000000", "0", "rest:valebridge");
                yield return X("valebridge", n, "VALE", assets,
                    "0.03", "1", "10000000", "0", "rest:valebridge");
            }
        }

        /// <summary>SWIFT bridge (blockchainswiftbridge workload):
        /// SWIFT-net <-> chain settlement endpoints.</summary>
        private static IEnumerable<BridgeSpec> SwiftBridgeSpecs()
        {
            var chains = new[] { "ETHEREUM", "BITCOIN", "KORECHAIN", "TRON", "SOLANA" };
            var assets = new[] { "USD", "EUR", "ZAR", "GBP", "USDT", "USDC",
                                 "KORE", "BTC", "ETH" };
            foreach (var c in chains)
            {
                yield return X("swiftbridge", "SWIFT_NET", c, assets,
                    "0.04", "100", "50000000", "0", "rest:swiftbridge");
                yield return X("swiftbridge", c, "SWIFT_NET", assets,
                    "0.04", "100", "50000000", "0", "rest:swiftbridge");
            }
        }

        /// <summary>LifeBridge (life-os / life-orchestrator / life-os-mcp).</summary>
        private static IEnumerable<BridgeSpec> LifeBridgeSpecs()
        {
            var eps = new[] { "LIFE_OS", "KORECHAIN", "KORESAFE", "VALE" };
            foreach (var a in eps)
                foreach (var b in eps.Where(x => x != a))
                    yield return X("lifebridge", a, b,
                        new[] { "KORE", "LIFE", "USDT", "USDC", "USD", "ZAR" },
                        "0.02", "1", "5000000", "0", "rest:lifebridge");
        }

        /// <summary>Ledger bridge: ledger-core + satellite ledgers +
        /// UniversalLedgerBridge inter-ledger finality.</summary>
        private static IEnumerable<BridgeSpec> LedgerBridgeSpecs()
        {
            var eps = new[] { "LEDGER_CORE", "JPM_LEDGER", "BALKC_LEDGER",
                              "KOREVAULT_LEDGER", "KORELEDGER", "LEDGER_TRUTH",
                              "KORECHAIN" };
            foreach (var a in eps)
                foreach (var b in eps.Where(x => x != a))
                    yield return X("ledgerbridge", a, b,
                        new[] { "KORE", "USD", "EUR", "ZAR", "USDT", "BONDS", "VOUCHERS" },
                        "0.01", "0.000001", "1000000000", "0", "rest:ledgerbridge");
        }

        /// <summary>Continental bridge: edge-*-bank-* deployments hub-spoke
        /// into CONTINENTAL-HUB (ZA/UG/NA/EU/AU/CN/SEA).</summary>
        private static IEnumerable<BridgeSpec> ContinentalSpecs()
        {
            foreach (var e in ContinentalEdges)
            {
                yield return X("continentalbridge", e, "CONTINENTAL_HUB",
                    FiatMesh, "0.05", "1", "25000000", "0", "rest:continentalbridge");
                yield return X("continentalbridge", "CONTINENTAL_HUB", e,
                    FiatMesh, "0.05", "1", "25000000", "0", "rest:continentalbridge");
            }
        }

        /// <summary>Provider rails for RailTopology: endpoints + carried assets,
        /// derived from the registered specs.</summary>
        public static readonly IReadOnlyDictionary<string, (string[] Members, string[] Assets)> ProviderRails =
            BuildProviderRails();

        private static Dictionary<string, (string[], string[])> BuildProviderRails()
        {
            var rails = new Dictionary<string, (HashSet<string>, HashSet<string>)>();
            foreach (var s in All.Values)
            {
                // rail name is the provider family (first token before ":")
                var railName = s.Provider switch
                {
                    "thorchain" or "renbridge" or "gold_tokenization" or
                    "gold_redemption" or "fiat_gateway" or "fiat_onramp"
                        => "BTCBRIDGE",
                    "koresafe-vale" => "KORESAFE-BRIDGES",
                    "korenet-bridges" => "KORENET-BRIDGES",
                    _ => s.Provider.ToUpperInvariant(),
                };
                if (!rails.TryGetValue(railName, out var r))
                    rails[railName] = r = (new(StringComparer.OrdinalIgnoreCase),
                                           new(StringComparer.OrdinalIgnoreCase));
                r.Item1.Add(s.SourceTerminal);
                r.Item1.Add(s.TargetTerminal);
                foreach (var a in s.Assets) r.Item2.Add(a);
            }
            // umbrella rails from the fleet inventory — topology coverage
            // only (their pair configs live upstream; no specs => router
            // won't route on them)
            var umbrella = new Dictionary<string, (string[], string[])>
            {
                ["OMNIBRIDGE"] = (
                    new[] { "ETH-CHAIN", "SOL-CHAIN", "ALGO-CHAIN", "KORECHAIN-EP",
                            "BTC-CHAIN", "AVAX-CHAIN", "ARB-CHAIN", "BSC-CHAIN",
                            "POLYGON-CHAIN", "TRON-CHAIN" },
                    new[] { "BTC", "ETH", "SOL", "ALGO", "KORE", "AVAX", "BNB",
                            "MATIC", "TRX", "USDT", "USDC" }),
                ["SOVEREIGNBRIDGE"] = (
                    new[] { "KORECHAIN-EP", "LEDGER-CORE", "SWIFT-NET", "VALE-HUB" },
                    new[] { "KORE", "USD", "EUR", "ZAR", "USDT", "USDC", "BONDS", "VOUCHERS" }),
                ["FIATBRIDGE"] = (
                    new[] { "USD-FIAT-GW", "SWIFT-NET", "VALE-HUB", "CITI-GW",
                            "JPM-GW", "BOC-GW", "CAPITEC-GW" },
                    new[] { "USD", "EUR", "ZAR", "GBP" }),
                ["DIGITALBRIDGE"] = (
                    new[] { "ETH-CHAIN", "BTC-CHAIN", "SOL-CHAIN", "KORECHAIN-EP",
                            "TRON-CHAIN" },
                    new[] { "BTC", "ETH", "SOL", "KORE", "USDT", "USDC", "TRX" }),
                ["UNIVERSALBRIDGES"] = (
                    new[] { "ETH-CHAIN", "BTC-CHAIN", "SOL-CHAIN", "ALGO-CHAIN",
                            "KORECHAIN-EP", "LEDGER-CORE", "SWIFT-NET", "VALE-HUB",
                            "LIFE-OS" },
                    new[] { "BTC", "ETH", "SOL", "ALGO", "KORE", "USDT", "USDC",
                            "USD", "EUR", "ZAR", "LIFE" }),
                // Vale liquidity mesh — coverage umbrella marking every bank
                // supernode and continental edge as Vale-reachable (routing
                // still goes through the valebridge specs above)
                ["VALE-LIQUIDITY"] = (
                    new[] { "VALE-HUB", "CITI-GW", "CAPITEC-GW", "JPM-GW",
                            "BOC-GW", "KORESAFE-GW", "OVEX-GW", "OKX-GW",
                            "WISE-GW" }
                        .Concat(ValeBankSupernodes.Select(n => Terminals[n]))
                        .Concat(ContinentalEdges.Select(e => Terminals[e]))
                        .ToArray(),
                    new[] { "USD", "EUR", "ZAR", "GBP", "SZL", "USDT", "USDC",
                            "BTC", "ETH", "KORE" }),
            };
            var result = rails.ToDictionary(
                kv => kv.Key,
                kv => (kv.Value.Item1.ToArray(), kv.Value.Item2.ToArray()));
            foreach (var kv in umbrella)
                result[kv.Key] = kv.Value;
            return result;
        }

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
