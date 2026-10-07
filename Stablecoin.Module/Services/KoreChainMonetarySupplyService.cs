using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Stablecoin.Module.Tokens;

namespace Stablecoin.Module.Services
{
    /// <summary>
    /// Computes KoreChain monetary aggregates (M0, M1) from on-chain token supply
    /// and the vault reserves backing issuance.
    ///
    ///   M0 = total reserve money held against issued instruments (base money).
    ///   M1 = M0 + circulating demand-redeemable stablecoin supply (e.g. KUSD).
    ///
    /// Wrapped assets (KETH, KBTC) are asset-backed and tracked separately; they are
    /// not part of the fiat money supply and are reported under collateral, not M1.
    /// </summary>
    public class KoreChainMonetarySupplyService
    {
        private readonly IAuditTrail _auditTrail;

        public KoreChainMonetarySupplyService(IAuditTrail auditTrail)
        {
            _auditTrail = auditTrail;
        }

        /// <param name="circulatingSupply">Symbol -> circulating supply (in display units).</param>
        /// <param name="reserves">Total base-money reserves backing issuance (M0).</param>
        public async Task<MonetaryAggregateResult> CalculateAggregatesAsync(
            IReadOnlyDictionary<string, double> circulatingSupply,
            double reserves)
        {
            var m1Instruments = circulatingSupply
                .Where(kv => KoreChainTokens.TryGet(kv.Key, out var t) && t!.Tier == MonetaryTier.M1)
                .ToDictionary(kv => kv.Key, kv => kv.Value);

            var m0 = reserves;
            var m1 = m0 + m1Instruments.Values.Sum();

            var result = new MonetaryAggregateResult
            {
                M0 = m0,
                M1 = m1,
                Components = m1Instruments,
                CalculatedAt = DateTime.UtcNow
            };

            await _auditTrail.LogAsync("MonetaryAggregatesCalculated", new
            {
                result.M0,
                result.M1,
                components = result.Components,
                timestamp = result.CalculatedAt
            });

            return result;
        }
    }

    public sealed class MonetaryAggregateResult
    {
        public double M0 { get; init; }
        public double M1 { get; init; }
        public IReadOnlyDictionary<string, double> Components { get; init; } = new Dictionary<string, double>();
        public DateTime CalculatedAt { get; init; }
    }
}
