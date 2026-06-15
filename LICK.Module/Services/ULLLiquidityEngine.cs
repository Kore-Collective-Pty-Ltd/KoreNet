using System;
using System.Collections.Generic;
using System.Linq;
using LICK.Module.Abstractions;
using LICK.Module.Models;
using Common.Fabric.ULL;

namespace LICK.Module.Services
{
    public class ULLLiquidityEngine : IULLLiquidityEngine
    {
        private readonly IConsensusGammaProvider _gamma;
        private readonly IQuantumComplianceSigmaProvider _sigma;

        public ULLLiquidityEngine(IConsensusGammaProvider gamma, IQuantumComplianceSigmaProvider sigma)
        {
            _gamma = gamma;
            _sigma = sigma;
        }

        public double ComputeLiquidity(DateTime t, IEnumerable<AssetLiquidityInput> inputs, double sigmaQce, Func<DateTime, double> gamma)
        {
            if (inputs == null) return 0d;
            
            var timeSeconds = Math.Max(0d, (t - DateTime.UnixEpoch).TotalSeconds);
            double sum = 0d;
            
            foreach (var asset in inputs)
            {
                var decayFactor = Math.Exp(-asset.Lambda * timeSeconds);
                var assetContribution = asset.Beta * asset.L_t * decayFactor;
                sum += assetContribution;
            }

            if (gamma != null)
            {
                var gammaIntegral = ComputeGammaIntegral(DateTime.UnixEpoch, t, gamma);
                sum += sigmaQce * gammaIntegral;
            }

            return Math.Max(0d, sum);
        }

        public double ComputeQuantumLiquidityMirroring(DateTime t, IEnumerable<AssetLiquidityInput> inputs, double sigmaQce, Func<DateTime, double> gamma)
        {
            if (inputs == null) return 0d;
            
            var timeSeconds = (t - DateTime.UnixEpoch).TotalSeconds;
            double ullLiquid = 0d;
            
            foreach (var asset in inputs)
            {
                var betaRiskWeight = Math.Min(1.0, Math.Max(0.0, asset.Beta));
                var lambdaDecay = Math.Exp(-asset.Lambda * timeSeconds);
                var assetLiquidity = betaRiskWeight * asset.L_t * lambdaDecay;
                ullLiquid += assetLiquidity;
            }
            
            if (gamma != null && sigmaQce > 0)
            {
                var gammaIntegral = ComputeKoreChainConsensusIntegral(DateTime.UnixEpoch, t, gamma);
                ullLiquid += sigmaQce * gammaIntegral;
            }
            
            return ullLiquid;
        }

        public double ComputeCrossAssetAggregation(IEnumerable<Common.Fabric.ULL.InstitutionLiquidity> institutions, double[] alphaWeights, double[] sigmaCompliance)
        {
            if (institutions == null || !institutions.Any()) return 0d;
            
            double globalLiquidity = 0d;
            var institutionList = institutions.ToList();
            
            for (int k = 0; k < institutionList.Count; k++)
            {
                var institution = institutionList[k];
                var alpha = k < alphaWeights.Length ? alphaWeights[k] : 1.0;
                var sigma = k < sigmaCompliance.Length ? sigmaCompliance[k] : 1.0;
                
                var maslOutput = ComputeMASL(institution, alpha);
                var qceOutput = ComputeQCE(maslOutput, sigma);
                
                globalLiquidity += qceOutput;
            }
            
            return globalLiquidity;
        }

        public GyroRebalanceResult ComputeGyroRebalancing(IEnumerable<InstitutionRiskPosition> institutions)
        {
            var institutionList = institutions.ToList();
            if (institutionList.Count < 3) return new GyroRebalanceResult { Directives = new List<GyroRebalanceDirective>() };
            
            var directives = new List<GyroRebalanceDirective>();
            var rhoGlobal = institutionList.Sum(inst => inst.RiskAdjustedLiquidity);
            var sigma = 1.0;
            
            for (int i = 0; i < institutionList.Count - 2; i++)
            {
                for (int j = i + 1; j < institutionList.Count - 1; j++)
                {
                    for (int k = j + 1; k < institutionList.Count; k++)
                    {
                        var instI = institutionList[i];
                        var instJ = institutionList[j];
                        var instK = institutionList[k];
                        
                        var thirdDerivativeU = ComputeThirdDerivativeUtility(instI, instJ, instK);
                        var riskRatio = (instI.RiskAdjustedLiquidity * instJ.RiskAdjustedLiquidity * instK.RiskAdjustedLiquidity) / 
                                       (rhoGlobal == 0 ? 1 : rhoGlobal);
                        
                        var distanceSquared = ComputeDistanceSquared(instI.Position, instJ.Position, instK.Position);
                        var exponentialFactor = Math.Exp(-distanceSquared / (sigma * sigma));
                        
                        var deltaLiquidity = thirdDerivativeU * riskRatio * exponentialFactor;
                        
                        directives.Add(new GyroRebalanceDirective
                        {
                            InstitutionI = instI.Id,
                            InstitutionJ = instJ.Id,
                            InstitutionK = instK.Id,
                            DeltaLiquidity = deltaLiquidity,
                            UtilityDerivative = thirdDerivativeU,
                            RiskRatio = riskRatio,
                            DistanceFactor = exponentialFactor
                        });
                    }
                }
            }
            
            return new GyroRebalanceResult { Directives = directives };
        }

        private double ComputeGammaIntegral(DateTime start, DateTime end, Func<DateTime, double> gamma)
        {
            if (end <= start) return 0d;
            
            var steps = 128;
            var dt = (end - start).TotalSeconds / steps;
            var integral = 0d;
            var current = start;
            var previousValue = gamma(current);
            
            for (int i = 1; i <= steps; i++)
            {
                current = start.AddSeconds(dt * i);
                var currentValue = gamma(current);
                integral += 0.5 * (previousValue + currentValue) * dt;
                previousValue = currentValue;
            }
            
            return integral;
        }

        private double ComputeKoreChainConsensusIntegral(DateTime start, DateTime end, Func<DateTime, double> gamma)
        {
            if (end <= start) return 0d;
            
            var steps = 256;
            var dt = (end - start).TotalSeconds / steps;
            var integral = 0d;
            
            for (int i = 0; i < steps; i++)
            {
                var t1 = start.AddSeconds(dt * i);
                var t2 = start.AddSeconds(dt * (i + 1));
                var midpoint = start.AddSeconds(dt * (i + 0.5));
                
                var gammaValue = gamma(midpoint);
                integral += gammaValue * dt;
            }
            
            return integral;
        }

        private double ComputeMASL(Common.Fabric.ULL.InstitutionLiquidity institution, double alpha)
        {
            if (institution?.AssetLiquidity == null) return 0d;
            
            return institution.AssetLiquidity.Values.Sum() * alpha;
        }

        private double ComputeQCE(double maslOutput, double sigma)
        {
            return maslOutput * sigma;
        }

        private double ComputeThirdDerivativeUtility(InstitutionRiskPosition instI, InstitutionRiskPosition instJ, InstitutionRiskPosition instK)
        {
            var deltaRi = 0.001;
            var deltaRj = 0.001;
            var deltaRk = 0.001;
            
            var baseUtility = ComputeUtility(instI.RiskAdjustedLiquidity, instJ.RiskAdjustedLiquidity, instK.RiskAdjustedLiquidity);
            var perturbedUtility = ComputeUtility(
                instI.RiskAdjustedLiquidity + deltaRi,
                instJ.RiskAdjustedLiquidity + deltaRj,
                instK.RiskAdjustedLiquidity + deltaRk
            );
            
            return (perturbedUtility - baseUtility) / (deltaRi * deltaRj * deltaRk);
        }

        private double ComputeUtility(double rhoI, double rhoJ, double rhoK)
        {
            return Math.Log(1 + rhoI) + Math.Log(1 + rhoJ) + Math.Log(1 + rhoK) - 0.5 * (rhoI * rhoI + rhoJ * rhoJ + rhoK * rhoK);
        }

        private double ComputeDistanceSquared(RiskPosition posI, RiskPosition posJ, RiskPosition posK)
        {
            var distIJ = Math.Pow(posI.X - posJ.X, 2) + Math.Pow(posI.Y - posJ.Y, 2);
            var distJK = Math.Pow(posJ.X - posK.X, 2) + Math.Pow(posJ.Y - posK.Y, 2);
            var distKI = Math.Pow(posK.X - posI.X, 2) + Math.Pow(posK.Y - posI.Y, 2);
            
            return distIJ + distJK + distKI;
        }

        public async Task<double> ComputeSnapshotAsync(
            IReadOnlyCollection<AssetLiquidityInput> inputs,
            double sigmaQce,
            IReadOnlyList<(double t, double gamma)> consensusSeries,
            double nowT,
            CancellationToken ct = default)
        {
            var baseSum = inputs.Sum(i => i.Beta * i.L_t * Math.Exp(-i.Lambda * nowT));
            double sigma = sigmaQce > 0 ? sigmaQce : await _sigma.GetSigmaAsync(ct);
            var series = consensusSeries;
            if (series == null || series.Count == 0)
            {
                var est = await _gamma.GetRollingEstimateAsync(ct);
                return baseSum + sigma * est * nowT;
            }

            double integral = 0.0;
            for (int k = 1; k < series.Count; k++)
            {
                var (t0, g0) = series[k - 1];
                var (t1, g1) = series[k];
                var dt = t1 - t0;
                if (dt > 0)
                {
                    integral += 0.5 * (g0 + g1) * dt;
                }
            }

            return baseSum + sigma * integral;
        }
    }

    public class InstitutionRiskPosition
    {
        public string Id { get; set; } = string.Empty;
        public double RiskAdjustedLiquidity { get; set; }
        public RiskPosition Position { get; set; } = new();
    }

    public class RiskPosition
    {
        public double X { get; set; }
        public double Y { get; set; }
    }

    public class GyroRebalanceResult
    {
        public List<GyroRebalanceDirective> Directives { get; set; } = new();
    }

    public class GyroRebalanceDirective
    {
        public string InstitutionI { get; set; } = string.Empty;
        public string InstitutionJ { get; set; } = string.Empty;
        public string InstitutionK { get; set; } = string.Empty;
        public double DeltaLiquidity { get; set; }
        public double UtilityDerivative { get; set; }
        public double RiskRatio { get; set; }
        public double DistanceFactor { get; set; }
    }
}
