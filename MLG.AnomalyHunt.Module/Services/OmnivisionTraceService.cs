using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using MLG.AnomalyHunt.Module.Configuration;
using MLG.AnomalyHunt.Module.Models;

namespace MLG.AnomalyHunt.Module.Evidence
{
    /// <summary>
    /// Omnivision trace service for creating immutable audit trails
    /// Links every artifact and event in an immutable chain
    /// </summary>
    public interface IOmnivisionTraceService
    {
        Task<OmnivisionTrace> CreateTraceAsync(EvidencePack pack, CancellationToken ct = default);
        Task<OmnivisionTrace> AppendEventAsync(string traceId, OmnivisionEvent evt, CancellationToken ct = default);
        Task<bool> VerifyChainIntegrityAsync(OmnivisionTrace trace, CancellationToken ct = default);
    }

    public class OmnivisionTraceService : IOmnivisionTraceService
    {
        private readonly ILogger<OmnivisionTraceService> _logger;
        private readonly MLGAnomalyHuntConfig _config;
        private readonly Dictionary<string, OmnivisionTrace> _traceCache = new();

        public OmnivisionTraceService(ILogger<OmnivisionTraceService> logger, MLGAnomalyHuntConfig config)
        {
            _logger = logger;
            _config = config;
        }

        public async Task<OmnivisionTrace> CreateTraceAsync(EvidencePack pack, CancellationToken ct = default)
        {
            _logger.LogInformation("Creating Omnivision trace for evidence pack {PackId}", pack.PackId);

            var trace = new OmnivisionTrace
            {
                TraceId = $"OMNI-{pack.PackId}-{DateTime.UtcNow:yyyyMMddHHmmss}",
                ChainId = $"CHAIN-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 32),
                CreatedAt = DateTime.UtcNow,
                Events = new List<OmnivisionEvent>()
            };

            var genesisEvent = new OmnivisionEvent
            {
                EventId = $"EVT-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 32),
                EventType = "GENESIS",
                Timestamp = DateTime.UtcNow,
                EventData = new Dictionary<string, object>
                {
                    ["packId"] = pack.PackId,
                    ["caseId"] = pack.CaseId,
                    ["manifestHash"] = pack.Manifest.ManifestHash
                }
            };
            genesisEvent.ArtifactHash = ComputeEventHash(genesisEvent, null);
            trace.Events.Add(genesisEvent);

            string previousHash = genesisEvent.ArtifactHash;

            foreach (var artifact in pack.Artifacts)
            {
                ct.ThrowIfCancellationRequested();

                var artifactEvent = new OmnivisionEvent
                {
                    EventId = $"EVT-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 32),
                    EventType = "ARTIFACT_ADDED",
                    Timestamp = DateTime.UtcNow,
                    ArtifactId = artifact.ArtifactId,
                    ArtifactHash = artifact.Hash,
                    EventData = new Dictionary<string, object>
                    {
                        ["artifactType"] = artifact.ArtifactType,
                        ["storagePointer"] = artifact.StoragePointer,
                        ["sizeBytes"] = artifact.SizeBytes
                    }
                };

                artifactEvent.ArtifactHash = ComputeEventHash(artifactEvent, previousHash);
                trace.Events.Add(artifactEvent);
                previousHash = artifactEvent.ArtifactHash;
            }

            foreach (var signature in pack.LICKSignatures)
            {
                var signatureEvent = new OmnivisionEvent
                {
                    EventId = $"EVT-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 32),
                    EventType = "LICK_SIGNATURE_APPLIED",
                    Timestamp = DateTime.UtcNow,
                    EventData = new Dictionary<string, object>
                    {
                        ["variant"] = signature.Variant,
                        ["signerId"] = signature.SignerId,
                        ["timestamp"] = signature.Timestamp
                    }
                };

                signatureEvent.ArtifactHash = ComputeEventHash(signatureEvent, previousHash);
                trace.Events.Add(signatureEvent);
                previousHash = signatureEvent.ArtifactHash;
            }

            foreach (var verification in pack.UVVerifications)
            {
                var verificationEvent = new OmnivisionEvent
                {
                    EventId = $"EVT-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 32),
                    EventType = "UV_VERIFICATION_COMPLETED",
                    Timestamp = DateTime.UtcNow,
                    EventData = new Dictionary<string, object>
                    {
                        ["variant"] = verification.Variant,
                        ["isValid"] = verification.IsValid,
                        ["verificationHash"] = verification.VerificationHash ?? ""
                    }
                };

                verificationEvent.ArtifactHash = ComputeEventHash(verificationEvent, previousHash);
                trace.Events.Add(verificationEvent);
                previousHash = verificationEvent.ArtifactHash;
            }

            var sealEvent = new OmnivisionEvent
            {
                EventId = $"EVT-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 32),
                EventType = "CHAIN_SEALED",
                Timestamp = DateTime.UtcNow,
                EventData = new Dictionary<string, object>
                {
                    ["eventCount"] = trace.Events.Count,
                    ["finalHash"] = previousHash
                }
            };
            sealEvent.ArtifactHash = ComputeEventHash(sealEvent, previousHash);
            trace.Events.Add(sealEvent);

            trace.ImmutableHash = sealEvent.ArtifactHash;

            _traceCache[trace.TraceId] = trace;

            _logger.LogInformation("Omnivision trace created: {TraceId} with {EventCount} events, chain hash: {Hash}",
                trace.TraceId, trace.Events.Count, trace.ImmutableHash);

            return trace;
        }

        public async Task<OmnivisionTrace> AppendEventAsync(string traceId, OmnivisionEvent evt, CancellationToken ct = default)
        {
            if (!_traceCache.TryGetValue(traceId, out var trace))
            {
                throw new InvalidOperationException($"Trace {traceId} not found");
            }

            var lastEvent = trace.Events[^1];
            if (lastEvent.EventType == "CHAIN_SEALED")
            {
                throw new InvalidOperationException($"Cannot append to sealed chain {traceId}");
            }

            evt.ArtifactHash = ComputeEventHash(evt, lastEvent.ArtifactHash);
            trace.Events.Add(evt);

            _logger.LogInformation("Event appended to trace {TraceId}: {EventType}", traceId, evt.EventType);

            return trace;
        }

        public async Task<bool> VerifyChainIntegrityAsync(OmnivisionTrace trace, CancellationToken ct = default)
        {
            _logger.LogInformation("Verifying chain integrity for trace {TraceId}", trace.TraceId);

            if (trace.Events.Count == 0)
            {
                _logger.LogWarning("Trace {TraceId} has no events", trace.TraceId);
                return false;
            }

            string? previousHash = null;

            foreach (var evt in trace.Events)
            {
                ct.ThrowIfCancellationRequested();

                var expectedHash = ComputeEventHash(evt, previousHash);

                if (evt.ArtifactHash != expectedHash)
                {
                    _logger.LogError("Chain integrity violation at event {EventId}: expected {Expected}, got {Actual}",
                        evt.EventId, expectedHash, evt.ArtifactHash);
                    return false;
                }

                previousHash = evt.ArtifactHash;
            }

            if (trace.ImmutableHash != previousHash)
            {
                _logger.LogError("Final chain hash mismatch: expected {Expected}, got {Actual}",
                    trace.ImmutableHash, previousHash);
                return false;
            }

            _logger.LogInformation("Chain integrity verified for trace {TraceId}: {EventCount} events valid",
                trace.TraceId, trace.Events.Count);

            return true;
        }

        private string ComputeEventHash(OmnivisionEvent evt, string? previousHash)
        {
            var eventData = new
            {
                eventId = evt.EventId,
                eventType = evt.EventType,
                timestamp = evt.Timestamp.ToString("O"),
                artifactId = evt.ArtifactId,
                eventDataJson = evt.EventData != null ? JsonSerializer.Serialize(evt.EventData) : "",
                previousHash = previousHash ?? "GENESIS"
            };

            var json = JsonSerializer.Serialize(eventData);
            using var sha256 = SHA256.Create();
            var bytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(json));
            return BitConverter.ToString(bytes).Replace("-", "").ToLowerInvariant();
        }
    }
}
