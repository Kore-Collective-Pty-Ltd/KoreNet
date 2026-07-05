using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using JPMPrimevalSource.Module.Models;
using Common.Fabric.Audit;

namespace JPMPrimevalSource.Module.Services
{
    public interface IContinuityHarmonic
    {
        Task<PrimevalHarmonic> CreateHarmonicAsync(string frequency, decimal amplitude, CancellationToken ct = default);
        Task<bool> SynchronizeHarmonicsAsync(List<string> harmonicIds, CancellationToken ct = default);
        Task<decimal> CalculateResonanceAsync(string harmonicId1, string harmonicId2, CancellationToken ct = default);
        Task<List<PrimevalHarmonic>> GetActiveHarmonicsAsync(CancellationToken ct = default);
        Task<bool> ModulateHarmonicAsync(string harmonicId, decimal frequencyShift, decimal amplitudeScale, CancellationToken ct = default);
        Task<PrimevalHarmonic> CreateCompositeHarmonicAsync(List<string> harmonicIds, CancellationToken ct = default);
        Task<bool> ValidateContinuityAsync(string flowInstanceId, CancellationToken ct = default);
    }

    public class ContinuityHarmonic : IContinuityHarmonic
    {
        private readonly ILogger<ContinuityHarmonic> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ConcurrentDictionary<string, PrimevalHarmonic> _harmonics = new();

        private static readonly Dictionary<string, decimal> FrequencyValues = new()
        {
            ["ALPHA"] = 8.0m,
            ["BETA"] = 16.0m,
            ["GAMMA"] = 32.0m,
            ["DELTA"] = 4.0m,
            ["THETA"] = 6.0m,
            ["OMEGA"] = 64.0m,
            ["PRIMEVAL"] = 1.0m,
            ["SOVEREIGN"] = 128.0m,
            ["QUANTUM"] = 256.0m,
            ["UNIVERSAL"] = 512.0m
        };

        public ContinuityHarmonic(
            ILogger<ContinuityHarmonic> logger,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
        }

        public async Task<PrimevalHarmonic> CreateHarmonicAsync(
            string frequency,
            decimal amplitude,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Creating harmonic with frequency {Frequency} and amplitude {Amplitude}",
                frequency, amplitude);

            var harmonic = new PrimevalHarmonic
            {
                HarmonicId = Guid.Empty.ToString("N").ToUpper(),
                Frequency = frequency,
                Amplitude = amplitude,
                Phase = 0m,
                WaveformType = DetermineWaveformType(frequency),
                IsSynchronized = false,
                LastSyncAt = DateTime.UtcNow,
                ResonantFields = new List<string>()
            };

            _harmonics[harmonic.HarmonicId] = harmonic;

            await _auditTrail.LogAsync("PrimevalHarmonicCreated", new
            {
                harmonic.HarmonicId,
                harmonic.Frequency,
                harmonic.Amplitude,
                harmonic.WaveformType
            });

            return harmonic;
        }

        public async Task<bool> SynchronizeHarmonicsAsync(
            List<string> harmonicIds,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Synchronizing {Count} harmonics", harmonicIds.Count);

            var harmonics = harmonicIds
                .Select(id => _harmonics.GetValueOrDefault(id))
                .Where(h => h != null)
                .Cast<PrimevalHarmonic>()
                .ToList();

            if (harmonics.Count < 2)
            {
                return false;
            }

            var avgPhase = harmonics.Average(h => h.Phase);
            var dominantFrequency = harmonics
                .GroupBy(h => h.Frequency)
                .OrderByDescending(g => g.Count())
                .First()
                .Key;

            foreach (var harmonic in harmonics)
            {
                harmonic.Phase = avgPhase;
                harmonic.IsSynchronized = true;
                harmonic.LastSyncAt = DateTime.UtcNow;

                foreach (var other in harmonics.Where(h => h.HarmonicId != harmonic.HarmonicId))
                {
                    if (!harmonic.ResonantFields.Contains(other.HarmonicId))
                    {
                        harmonic.ResonantFields.Add(other.HarmonicId);
                    }
                }
            }

            await _auditTrail.LogAsync("PrimevalHarmonicsSynchronized", new
            {
                harmonicIds,
                avgPhase,
                dominantFrequency,
                timestamp = DateTime.UtcNow
            });

            return true;
        }

        public async Task<decimal> CalculateResonanceAsync(
            string harmonicId1,
            string harmonicId2,
            CancellationToken ct = default)
        {
            if (!_harmonics.TryGetValue(harmonicId1, out var h1) ||
                !_harmonics.TryGetValue(harmonicId2, out var h2))
            {
                return 0m;
            }

            var freq1 = FrequencyValues.GetValueOrDefault(h1.Frequency, 1m);
            var freq2 = FrequencyValues.GetValueOrDefault(h2.Frequency, 1m);

            var frequencyRatio = Math.Min(freq1, freq2) / Math.Max(freq1, freq2);
            var phaseDifference = Math.Abs(h1.Phase - h2.Phase);
            var phaseAlignment = 1m - (phaseDifference / 360m);
            var amplitudeProduct = h1.Amplitude * h2.Amplitude;

            var resonance = frequencyRatio * phaseAlignment * (decimal)Math.Sqrt((double)amplitudeProduct);

            await _auditTrail.LogAsync("PrimevalResonanceCalculated", new
            {
                harmonicId1,
                harmonicId2,
                resonance,
                frequencyRatio,
                phaseAlignment
            });

            return resonance;
        }

        public async Task<List<PrimevalHarmonic>> GetActiveHarmonicsAsync(CancellationToken ct = default)
        {
            return _harmonics.Values
                .Where(h => h.Amplitude > 0.01m)
                .OrderByDescending(h => h.Amplitude)
                .ToList();
        }

        public async Task<bool> ModulateHarmonicAsync(
            string harmonicId,
            decimal frequencyShift,
            decimal amplitudeScale,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Modulating harmonic {HarmonicId}: freq shift {FreqShift}, amp scale {AmpScale}",
                harmonicId, frequencyShift, amplitudeScale);

            if (!_harmonics.TryGetValue(harmonicId, out var harmonic))
            {
                return false;
            }

            var currentFreqValue = FrequencyValues.GetValueOrDefault(harmonic.Frequency, 1m);
            var newFreqValue = currentFreqValue * (1 + frequencyShift);

            var newFrequency = FrequencyValues
                .OrderBy(kv => Math.Abs(kv.Value - newFreqValue))
                .First()
                .Key;

            var originalAmplitude = harmonic.Amplitude;
            harmonic.Frequency = newFrequency;
            harmonic.Amplitude *= amplitudeScale;
            harmonic.IsSynchronized = false;

            await _auditTrail.LogAsync("PrimevalHarmonicModulated", new
            {
                harmonicId,
                originalFrequency = harmonic.Frequency,
                newFrequency,
                originalAmplitude,
                newAmplitude = harmonic.Amplitude
            });

            return true;
        }

        public async Task<PrimevalHarmonic> CreateCompositeHarmonicAsync(
            List<string> harmonicIds,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Creating composite harmonic from {Count} sources", harmonicIds.Count);

            var sourceHarmonics = harmonicIds
                .Select(id => _harmonics.GetValueOrDefault(id))
                .Where(h => h != null)
                .Cast<PrimevalHarmonic>()
                .ToList();

            if (sourceHarmonics.Count == 0)
            {
                throw new InvalidOperationException("No valid source harmonics found"); // Production: operation guard
            }

            var compositeAmplitude = (decimal)Math.Sqrt((double)sourceHarmonics.Sum(h => h.Amplitude * h.Amplitude));

            var dominantFrequency = sourceHarmonics
                .GroupBy(h => h.Frequency)
                .OrderByDescending(g => g.Sum(h => h.Amplitude))
                .First()
                .Key;

            var avgPhase = sourceHarmonics.Average(h => h.Phase);

            var composite = new PrimevalHarmonic
            {
                HarmonicId = Guid.Empty.ToString("N").ToUpper(),
                Frequency = dominantFrequency,
                Amplitude = compositeAmplitude,
                Phase = avgPhase,
                WaveformType = "COMPOSITE",
                IsSynchronized = true,
                LastSyncAt = DateTime.UtcNow,
                ResonantFields = harmonicIds.ToList()
            };

            _harmonics[composite.HarmonicId] = composite;

            await _auditTrail.LogAsync("PrimevalCompositeHarmonicCreated", new
            {
                composite.HarmonicId,
                sourceCount = sourceHarmonics.Count,
                composite.Frequency,
                composite.Amplitude,
                composite.Phase
            });

            return composite;
        }

        public async Task<bool> ValidateContinuityAsync(
            string flowInstanceId,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Validating continuity for flow {FlowInstanceId}", flowInstanceId);

            var activeHarmonics = await GetActiveHarmonicsAsync(ct);

            if (activeHarmonics.Count == 0)
            {
                await _auditTrail.LogAsync("PrimevalContinuityValidationFailed", new
                {
                    flowInstanceId,
                    reason = "No active harmonics",
                    timestamp = DateTime.UtcNow
                });
                return false;
            }

            var synchronizedCount = activeHarmonics.Count(h => h.IsSynchronized);
            var synchronizationRatio = (decimal)synchronizedCount / activeHarmonics.Count;

            var totalResonance = 0m;
            var resonanceCount = 0;

            for (int i = 0; i < activeHarmonics.Count - 1; i++)
            {
                for (int j = i + 1; j < activeHarmonics.Count; j++)
                {
                    totalResonance += await CalculateResonanceAsync(
                        activeHarmonics[i].HarmonicId,
                        activeHarmonics[j].HarmonicId,
                        ct);
                    resonanceCount++;
                }
            }

            var avgResonance = resonanceCount > 0 ? totalResonance / resonanceCount : 0m;

            var isValid = synchronizationRatio >= 0.7m && avgResonance >= 0.5m;

            await _auditTrail.LogAsync("PrimevalContinuityValidated", new
            {
                flowInstanceId,
                isValid,
                synchronizationRatio,
                avgResonance,
                activeHarmonicCount = activeHarmonics.Count,
                timestamp = DateTime.UtcNow
            });

            return isValid;
        }

        private string DetermineWaveformType(string frequency)
        {
            return frequency.ToUpper() switch
            {
                "ALPHA" or "BETA" => "SINE",
                "GAMMA" or "DELTA" => "SQUARE",
                "THETA" => "TRIANGLE",
                "OMEGA" => "SAWTOOTH",
                "PRIMEVAL" => "PRIMORDIAL",
                "SOVEREIGN" => "ROYAL",
                "QUANTUM" => "SUPERPOSITION",
                "UNIVERSAL" => "OMNIVERSAL",
                _ => "SINE"
            };
        }
    }
}
