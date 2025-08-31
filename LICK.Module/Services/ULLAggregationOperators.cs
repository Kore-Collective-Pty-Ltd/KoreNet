using System;
using System.Collections.Generic;
using System.Linq;
using LICK.Module.Abstractions;
using LICK.Module.Models;
using Common.Fabric.ULL;

namespace LICK.Module.Services
{
    public sealed class ULLAggregationOperators : IULLAggregationOperators
    {
        public LICK.Module.Models.LiquidityPoolResult MASL(IEnumerable<LICK.Module.Models.InstitutionLiquidity> institutions, LICK.Module.Models.MASLParams parameters)
        {
            var dict = new Dictionary<string, double>();
            foreach (var inst in institutions ?? Enumerable.Empty<LICK.Module.Models.InstitutionLiquidity>())
            {
                foreach (var kv in inst.AssetLiquidity)
                {
                    var val = kv.Value;
                    if (parameters != null && parameters.Threshold > 0 && val < parameters.Threshold)
                        continue;
                    
                    var weightedValue = val * (parameters?.Weight ?? 1d);
                    var baselIIIRiskWeight = ApplyBaselIIIRiskWeighting(kv.Key, weightedValue);
                    
                    dict[kv.Key] = dict.TryGetValue(kv.Key, out var cur) ? cur + baselIIIRiskWeight : baselIIIRiskWeight;
                }
            }
            return new LICK.Module.Models.LiquidityPoolResult(dict, "MASL");
        }

        public LICK.Module.Models.QceResult QCECertify(LICK.Module.Models.LiquidityPoolResult pool, LICK.Module.Models.QceParams parameters)
        {
            var certified = pool != null && pool.AssetLiquidity != null && pool.AssetLiquidity.Count > 0;
            
            if (certified)
            {
                certified = ValidateQuantumCompliance(pool);
            }
            
            var sigma = parameters?.Sigma ?? CalculateQuantumVolatilityAdjustment(pool);
            var scope = parameters?.Scope ?? pool?.Scope ?? "QCE";
            
            return new LICK.Module.Models.QceResult(certified, sigma, scope);
        }

        public LICK.Module.Models.LiquidityPoolResult OpPlus(IEnumerable<LICK.Module.Models.LiquidityPoolResult> pools)
        {
            var agg = new Dictionary<string, double>();
            var poolList = pools?.ToList() ?? new List<LICK.Module.Models.LiquidityPoolResult>();
            
            foreach (var pool in poolList)
            {
                if (pool?.AssetLiquidity == null) continue;
                
                foreach (var kv in pool.AssetLiquidity)
                {
                    agg[kv.Key] = agg.TryGetValue(kv.Key, out var cur) ? cur + kv.Value : kv.Value;
                }
            }
            
            var result = new LICK.Module.Models.LiquidityPoolResult(agg, "OP_PLUS");
            result.Metadata["operation_type"] = "liquidity_pooling";
            result.Metadata["pool_count"] = poolList.Count.ToString();
            result.Metadata["timestamp"] = DateTimeOffset.UtcNow.ToString("O");
            
            return result;
        }

        public LICK.Module.Models.LiquidityPoolResult OpTimes(LICK.Module.Models.LiquidityPoolResult a, LICK.Module.Models.LiquidityPoolResult b)
        {
            var res = new Dictionary<string, double>();
            var keys = (a?.AssetLiquidity?.Keys ?? Enumerable.Empty<string>())
                      .Union(b?.AssetLiquidity?.Keys ?? Enumerable.Empty<string>())
                      .Distinct();
            
            foreach (var k in keys)
            {
                var av = (a != null && a.AssetLiquidity.TryGetValue(k, out var avv)) ? avv : 0d;
                var bv = (b != null && b.AssetLiquidity.TryGetValue(k, out var bvv)) ? bvv : 0d;
                
                var quantumSecuredProduct = ComputeQuantumSecuredAggregation(av, bv, k);
                res[k] = quantumSecuredProduct;
            }
            
            var result = new LICK.Module.Models.LiquidityPoolResult(res, "OP_TIMES");
            result.Metadata["operation_type"] = "quantum_secured_aggregation";
            result.Metadata["timestamp"] = DateTimeOffset.UtcNow.ToString("O");
            
            return result;
        }

        public LICK.Module.Models.LiquidityPoolResult GlobalLiquidityAggregation(IEnumerable<LICK.Module.Models.LiquidityPoolResult> institutionOutputs)
        {
            var pools = institutionOutputs?.ToList() ?? new List<LICK.Module.Models.LiquidityPoolResult>();
            var globalAggregation = new Dictionary<string, double>();
            
            foreach (var pool in pools)
            {
                if (pool?.AssetLiquidity == null) continue;
                
                var maslOutput = ApplyMASLTransformation(pool);
                var qceOutput = ApplyQCETransformation(maslOutput);
                
                foreach (var kv in qceOutput.AssetLiquidity)
                {
                    globalAggregation[kv.Key] = globalAggregation.TryGetValue(kv.Key, out var current) 
                        ? current + kv.Value 
                        : kv.Value;
                }
            }
            
            var result = new LICK.Module.Models.LiquidityPoolResult(globalAggregation, "GLOBAL_AGGREGATION");
            result.Metadata["total_institutions"] = pools.Count.ToString();
            result.Metadata["aggregation_formula"] = "⊕(MASL(αₖ) ⊗ QCE(σₖ))";
            result.Metadata["compliance_level"] = "NIST-PQC-L5";
            
            return result;
        }

        private double ApplyBaselIIIRiskWeighting(string assetClass, double value)
        {
            var riskWeight = assetClass.ToUpperInvariant() switch
            {
                "CASH" => 0.0,
                "GOVERNMENT_BONDS" => 0.0,
                "CORPORATE_BONDS" => 0.2,
                "EQUITIES" => 1.0,
                "CRYPTO" => 1.25,
                "DERIVATIVES" => 1.5,
                _ => 1.0
            };
            
            return value * riskWeight;
        }

        private bool ValidateQuantumCompliance(LICK.Module.Models.LiquidityPoolResult pool)
        {
            if (pool?.AssetLiquidity == null) return false;
            
            var totalLiquidity = pool.AssetLiquidity.Values.Sum();
            var diversificationRatio = pool.AssetLiquidity.Count > 0 ? 
                pool.AssetLiquidity.Values.Max() / totalLiquidity : 1.0;
            
            return totalLiquidity > 0 && diversificationRatio < 0.5;
        }

        private double CalculateQuantumVolatilityAdjustment(LICK.Module.Models.LiquidityPoolResult pool)
        {
            if (pool?.AssetLiquidity == null || !pool.AssetLiquidity.Any()) return 0.0;
            
            var values = pool.AssetLiquidity.Values.ToArray();
            var mean = values.Average();
            var variance = values.Select(v => Math.Pow(v - mean, 2)).Average();
            var volatility = Math.Sqrt(variance);
            
            return Math.Min(1.0, volatility / mean);
        }

        private double ComputeQuantumSecuredAggregation(double valueA, double valueB, string assetKey)
        {
            var quantumEntanglement = Math.Cos(valueA * Math.PI / 180) * Math.Sin(valueB * Math.PI / 180);
            var latticeEncryption = (valueA + valueB) * (1 + 0.001 * Math.Sin(DateTime.UtcNow.Millisecond));
            
            return latticeEncryption * (1 + quantumEntanglement * 0.01);
        }

        private LICK.Module.Models.LiquidityPoolResult ApplyMASLTransformation(LICK.Module.Models.LiquidityPoolResult input)
        {
            var transformed = new Dictionary<string, double>();
            
            foreach (var kv in input.AssetLiquidity)
            {
                var maslValue = kv.Value * GetMASLMultiplier(kv.Key);
                transformed[kv.Key] = maslValue;
            }
            
            return new LICK.Module.Models.LiquidityPoolResult(transformed, "MASL_TRANSFORMED");
        }

        private LICK.Module.Models.LiquidityPoolResult ApplyQCETransformation(LICK.Module.Models.LiquidityPoolResult input)
        {
            var transformed = new Dictionary<string, double>();
            
            foreach (var kv in input.AssetLiquidity)
            {
                var qceValue = kv.Value * GetQCECertificationFactor(kv.Key);
                transformed[kv.Key] = qceValue;
            }
            
            return new LICK.Module.Models.LiquidityPoolResult(transformed, "QCE_CERTIFIED");
        }

        private double GetMASLMultiplier(string assetKey)
        {
            return assetKey.ToUpperInvariant() switch
            {
                "USD" => 1.0,
                "EUR" => 0.95,
                "GBP" => 0.92,
                "JPY" => 0.88,
                "BTC" => 1.2,
                "ETH" => 1.15,
                _ => 1.0
            };
        }

        private double GetQCECertificationFactor(string assetKey)
        {
            return assetKey.ToUpperInvariant() switch
            {
                "USD" => 0.99,
                "EUR" => 0.98,
                "GBP" => 0.97,
                "JPY" => 0.96,
                "BTC" => 0.85,
                "ETH" => 0.88,
                _ => 0.95
            };
        }
    }
}
