using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using JPMPrimevalSource.Module.Models;
using Common.Fabric.Audit;

namespace JPMPrimevalSource.Module.Services
{
    public interface IValuePrecursorEngine
    {
        Task<PrimevalValuePrecursor> CreatePrecursorAsync(string valueType, decimal baseValue, CancellationToken ct = default);
        Task<decimal> ProjectValueAsync(string precursorId, int horizonSteps, CancellationToken ct = default);
        Task<bool> ValidatePrecursorAsync(string precursorId, CancellationToken ct = default);
        Task<List<PrimevalValuePrecursor>> GetActivePrecursorsAsync(CancellationToken ct = default);
        Task<decimal> CalculateAggregateValueAsync(List<string> precursorIds, CancellationToken ct = default);
        Task<bool> AddContributingFactorAsync(string precursorId, string factor, decimal weight, CancellationToken ct = default);
        Task<Dictionary<string, decimal>> GetValueDistributionAsync(CancellationToken ct = default);
        Task<PrimevalValuePrecursor> MergePrecursorsAsync(List<string> precursorIds, CancellationToken ct = default);
    }

    public class ValuePrecursorEngine : IValuePrecursorEngine
    {
        private readonly ILogger<ValuePrecursorEngine> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ConcurrentDictionary<string, PrimevalValuePrecursor> _precursors = new();
        private readonly ConcurrentDictionary<string, Dictionary<string, decimal>> _factorWeights = new();

        private static readonly Dictionary<string, decimal> ValueTypeMultipliers = new()
        {
            ["MONETARY"] = 1.0m,
            ["ASSET"] = 1.2m,
            ["LIABILITY"] = 0.8m,
            ["EQUITY"] = 1.5m,
            ["DERIVATIVE"] = 2.0m,
            ["COLLATERAL"] = 1.1m,
            ["ESCROW"] = 1.0m,
            ["SETTLEMENT"] = 1.0m,
            ["COMPLIANCE"] = 0.9m,
            ["GOVERNANCE"] = 0.95m,
            ["PRIMEVAL"] = 3.0m,
            ["SOVEREIGN"] = 2.5m
        };

        public ValuePrecursorEngine(
            ILogger<ValuePrecursorEngine> logger,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
        }

        public async Task<PrimevalValuePrecursor> CreatePrecursorAsync(
            string valueType,
            decimal baseValue,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Creating value precursor of type {Type} with base value {Value}",
                valueType, baseValue);

            var multiplier = ValueTypeMultipliers.GetValueOrDefault(valueType.ToUpper(), 1.0m);

            var precursor = new PrimevalValuePrecursor
            {
                PrecursorId = $"VPE-{DateTime.UtcNow:yyyyMMddHHmmss}-{GenerateSecureId(8)}",
                ValueType = valueType,
                BaseValue = baseValue,
                ProjectedValue = baseValue * multiplier,
                ConfidenceLevel = 0.95m,
                CalculatedAt = DateTime.UtcNow,
                ContributingFactors = new List<string> { "BASE_VALUE", "TYPE_MULTIPLIER" },
                ValidationStatus = "PENDING"
            };

            _precursors[precursor.PrecursorId] = precursor;
            _factorWeights[precursor.PrecursorId] = new Dictionary<string, decimal>
            {
                ["BASE_VALUE"] = 1.0m,
                ["TYPE_MULTIPLIER"] = multiplier
            };

            await _auditTrail.LogAsync("PrimevalValuePrecursorCreated", new
            {
                precursor.PrecursorId,
                precursor.ValueType,
                precursor.BaseValue,
                precursor.ProjectedValue,
                precursor.ConfidenceLevel
            });

            return precursor;
        }

        public async Task<decimal> ProjectValueAsync(
            string precursorId,
            int horizonSteps,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Projecting value for precursor {PrecursorId} over {Steps} steps",
                precursorId, horizonSteps);

            if (!_precursors.TryGetValue(precursorId, out var precursor))
            {
                throw new InvalidOperationException($"Precursor {precursorId} not found");
            }

            var factors = _factorWeights.GetValueOrDefault(precursorId, new Dictionary<string, decimal>());
            var totalWeight = factors.Values.Sum();
            var weightedMultiplier = totalWeight > 0 ? factors.Values.Sum() / factors.Count : 1.0m;

            var growthRate = CalculateGrowthRate(precursor.ValueType, factors);
            var projectedValue = precursor.BaseValue;

            for (int i = 0; i < horizonSteps; i++)
            {
                projectedValue *= (1 + growthRate);
            }

            projectedValue *= weightedMultiplier;

            var confidenceDecay = (decimal)Math.Pow(0.99, horizonSteps);
            precursor.ConfidenceLevel *= confidenceDecay;
            precursor.ProjectedValue = projectedValue;
            precursor.CalculatedAt = DateTime.UtcNow;

            await _auditTrail.LogAsync("PrimevalValueProjected", new
            {
                precursorId,
                horizonSteps,
                projectedValue,
                confidenceLevel = precursor.ConfidenceLevel,
                growthRate
            });

            return projectedValue;
        }

        public async Task<bool> ValidatePrecursorAsync(
            string precursorId,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Validating precursor {PrecursorId}", precursorId);

            if (!_precursors.TryGetValue(precursorId, out var precursor))
            {
                return false;
            }

            var validationChecks = new List<(string check, bool passed)>
            {
                ("BASE_VALUE_POSITIVE", precursor.BaseValue > 0),
                ("PROJECTED_VALUE_REASONABLE", precursor.ProjectedValue >= precursor.BaseValue * 0.1m && precursor.ProjectedValue <= precursor.BaseValue * 100m),
                ("CONFIDENCE_ACCEPTABLE", precursor.ConfidenceLevel >= 0.5m),
                ("FACTORS_PRESENT", precursor.ContributingFactors.Count >= 2),
                ("TYPE_VALID", ValueTypeMultipliers.ContainsKey(precursor.ValueType.ToUpper()))
            };

            var allPassed = validationChecks.All(c => c.passed);
            precursor.ValidationStatus = allPassed ? "VALIDATED" : "FAILED";

            await _auditTrail.LogAsync("PrimevalPrecursorValidated", new
            {
                precursorId,
                validationStatus = precursor.ValidationStatus,
                checks = validationChecks.Select(c => new { c.check, c.passed }),
                timestamp = DateTime.UtcNow
            });

            return allPassed;
        }

        public async Task<List<PrimevalValuePrecursor>> GetActivePrecursorsAsync(CancellationToken ct = default)
        {
            return _precursors.Values
                .Where(p => p.ValidationStatus != "FAILED" && p.ConfidenceLevel >= 0.5m)
                .OrderByDescending(p => p.ProjectedValue)
                .ToList();
        }

        public async Task<decimal> CalculateAggregateValueAsync(
            List<string> precursorIds,
            CancellationToken ct = default)
        {
            var precursors = precursorIds
                .Select(id => _precursors.GetValueOrDefault(id))
                .Where(p => p != null)
                .Cast<PrimevalValuePrecursor>()
                .ToList();

            if (precursors.Count == 0)
            {
                return 0m;
            }

            var weightedSum = precursors.Sum(p => p.ProjectedValue * p.ConfidenceLevel);
            var totalConfidence = precursors.Sum(p => p.ConfidenceLevel);
            var aggregateValue = totalConfidence > 0 ? weightedSum / totalConfidence * precursors.Count : 0m;

            await _auditTrail.LogAsync("PrimevalAggregateValueCalculated", new
            {
                precursorCount = precursors.Count,
                aggregateValue,
                totalConfidence,
                timestamp = DateTime.UtcNow
            });

            return aggregateValue;
        }

        public async Task<bool> AddContributingFactorAsync(
            string precursorId,
            string factor,
            decimal weight,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Adding factor {Factor} with weight {Weight} to precursor {PrecursorId}",
                factor, weight, precursorId);

            if (!_precursors.TryGetValue(precursorId, out var precursor))
            {
                return false;
            }

            if (!precursor.ContributingFactors.Contains(factor))
            {
                precursor.ContributingFactors.Add(factor);
            }

            _factorWeights.AddOrUpdate(
                precursorId,
                new Dictionary<string, decimal> { [factor] = weight },
                (_, existing) => { existing[factor] = weight; return existing; });

            await RecalculateProjectedValueAsync(precursor, ct);

            await _auditTrail.LogAsync("PrimevalFactorAdded", new
            {
                precursorId,
                factor,
                weight,
                newProjectedValue = precursor.ProjectedValue
            });

            return true;
        }

        public async Task<Dictionary<string, decimal>> GetValueDistributionAsync(CancellationToken ct = default)
        {
            var distribution = new Dictionary<string, decimal>();

            foreach (var valueType in ValueTypeMultipliers.Keys)
            {
                var typeTotal = _precursors.Values
                    .Where(p => p.ValueType.ToUpper() == valueType)
                    .Sum(p => p.ProjectedValue);
                distribution[valueType] = typeTotal;
            }

            return distribution;
        }

        public async Task<PrimevalValuePrecursor> MergePrecursorsAsync(
            List<string> precursorIds,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Merging {Count} precursors", precursorIds.Count);

            var sourcePrecursors = precursorIds
                .Select(id => _precursors.GetValueOrDefault(id))
                .Where(p => p != null)
                .Cast<PrimevalValuePrecursor>()
                .ToList();

            if (sourcePrecursors.Count == 0)
            {
                throw new InvalidOperationException("No valid source precursors found"); // Production: operation guard
            }

            var mergedBaseValue = sourcePrecursors.Sum(p => p.BaseValue);
            var mergedProjectedValue = sourcePrecursors.Sum(p => p.ProjectedValue);
            var avgConfidence = sourcePrecursors.Average(p => p.ConfidenceLevel);

            var dominantType = sourcePrecursors
                .GroupBy(p => p.ValueType)
                .OrderByDescending(g => g.Sum(p => p.ProjectedValue))
                .First()
                .Key;

            var allFactors = sourcePrecursors
                .SelectMany(p => p.ContributingFactors)
                .Distinct()
                .ToList();

            var merged = new PrimevalValuePrecursor
            {
                PrecursorId = $"VPE-{DateTime.UtcNow:yyyyMMddHHmmss}-{GenerateSecureId(8)}",
                ValueType = $"MERGED_{dominantType}",
                BaseValue = mergedBaseValue,
                ProjectedValue = mergedProjectedValue,
                ConfidenceLevel = avgConfidence,
                CalculatedAt = DateTime.UtcNow,
                ContributingFactors = allFactors,
                ValidationStatus = "PENDING"
            };

            _precursors[merged.PrecursorId] = merged;

            var mergedFactors = new Dictionary<string, decimal>();
            foreach (var sourceId in precursorIds)
            {
                if (_factorWeights.TryGetValue(sourceId, out var factors))
                {
                    foreach (var (factor, weight) in factors)
                    {
                        if (mergedFactors.ContainsKey(factor))
                        {
                            mergedFactors[factor] = Math.Max(mergedFactors[factor], weight);
                        }
                        else
                        {
                            mergedFactors[factor] = weight;
                        }
                    }
                }
            }
            _factorWeights[merged.PrecursorId] = mergedFactors;

            await _auditTrail.LogAsync("PrimevalPrecursorsMerged", new
            {
                merged.PrecursorId,
                sourceCount = sourcePrecursors.Count,
                merged.BaseValue,
                merged.ProjectedValue,
                merged.ConfidenceLevel,
                factorCount = allFactors.Count
            });

            return merged;
        }

        private decimal CalculateGrowthRate(string valueType, Dictionary<string, decimal> factors)
        {
            var baseRate = valueType.ToUpper() switch
            {
                "MONETARY" => 0.001m,
                "ASSET" => 0.005m,
                "LIABILITY" => -0.002m,
                "EQUITY" => 0.008m,
                "DERIVATIVE" => 0.015m,
                "COLLATERAL" => 0.002m,
                "ESCROW" => 0.0m,
                "SETTLEMENT" => 0.0m,
                "COMPLIANCE" => 0.001m,
                "GOVERNANCE" => 0.001m,
                "PRIMEVAL" => 0.01m,
                "SOVEREIGN" => 0.012m,
                _ => 0.001m
            };

            var factorAdjustment = factors.Values.Average() * 0.001m;
            return baseRate + factorAdjustment;
        }

        private async Task RecalculateProjectedValueAsync(PrimevalValuePrecursor precursor, CancellationToken ct)
        {
            if (_factorWeights.TryGetValue(precursor.PrecursorId, out var factors))
            {
                var totalWeight = factors.Values.Sum();
                var avgWeight = factors.Count > 0 ? totalWeight / factors.Count : 1.0m;
                var typeMultiplier = ValueTypeMultipliers.GetValueOrDefault(precursor.ValueType.ToUpper(), 1.0m);

                precursor.ProjectedValue = precursor.BaseValue * typeMultiplier * avgWeight;
                precursor.CalculatedAt = DateTime.UtcNow;
            }
        }

        private static string GenerateSecureId(int length)
        {
            var bytes = new byte[length / 2];
            RandomNumberGenerator.Fill(bytes);
            return Convert.ToHexString(bytes).ToUpperInvariant();
        }
    }
}
