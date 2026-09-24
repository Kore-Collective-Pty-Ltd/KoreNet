using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Models;
using KoreNet.API.Messaging;
using KoreNet.API.Services.Idempotency;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Fabric.Data.Repositories;

namespace KoreNet.API.Services
{
    public class SettlementCompletionService
    {
        private readonly ILogger<SettlementCompletionService> _logger;
        private readonly IEventPublisher _events;
        private readonly ISettlementIdempotencyStore _idemp;
        private readonly IConfiguration _config;
        private readonly IHostEnvironment _env;
        private readonly IULLRepository _ull;

        public SettlementCompletionService(ILogger<SettlementCompletionService> logger, IEventPublisher events, ISettlementIdempotencyStore idemp, IConfiguration config, IHostEnvironment env, IULLRepository ull)
        {
            _logger = logger;
            _events = events;
            _idemp = idemp;
            _config = config;
            _env = env;
            _ull = ull;
        }

        public async Task<OrchestrationResult> CompleteAsync(SettlementCompleteRequest req, CancellationToken ct = default)
        {
            var koreId = $"KORE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var scope = "settlement";
            var key = $"{req.Uetr}:{req.Pid}";
            var ttl = TimeSpan.FromSeconds(int.TryParse(_config["Idempotency:TTLSeconds"], out var s) ? s : 86400);

            var (exists, cached) = await _idemp.TryGetAsync(scope, key);
            if (exists && cached != null) return cached;

            var artifacts = new List<ArtifactRecord>();
            var events = new List<string>();
            var meta = new Dictionary<string, string>
            {
                ["uetr"] = req.Uetr,
                ["pid"] = req.Pid,
                ["koreId"] = koreId
            };

            await _events.PublishAsync("settlement.completion", new { type = SettlementEventNames.DestinationCreditPosted, uetr = req.Uetr, pid = req.Pid, koreId }, ct);
            events.Add(SettlementEventNames.DestinationCreditPosted);

            await _events.PublishAsync("settlement.completion", new { type = SettlementEventNames.RecipientAvailableConfirmed, uetr = req.Uetr, pid = req.Pid, koreId }, ct);
            events.Add(SettlementEventNames.RecipientAvailableConfirmed);

            if (string.Equals(_env.EnvironmentName, "Production", StringComparison.OrdinalIgnoreCase))
            {
                try
                {
                    var anchor = await _ull.AnchorTamperLockAsync(req.Uetr, req.Pid, koreId, Array.Empty<(string, string, string)>(), ct);

                    // Derive a deterministic 32-char hex artifact ID from the anchor transaction hash.
                    // Strip "0x" prefix if present, then take the first 32 hex characters.
                    var rawTxId = !string.IsNullOrWhiteSpace(anchor.TxId)
                        ? (anchor.TxId.StartsWith("0x", StringComparison.OrdinalIgnoreCase) ? anchor.TxId[2..] : anchor.TxId)
                        : string.Empty;
                    var artifactId = rawTxId.Length >= 32 ? rawTxId[..32] : rawTxId.PadRight(32, '0');

                    // Hard fail: an all-zero artifactId means the artifact-writer gRPC service is
                    // disconnected or the anchor returned no real transaction ID.
                    // Do NOT silently continue — block the entire postpaymentreport flow.
                    if (string.IsNullOrWhiteSpace(artifactId) || artifactId == "00000000000000000000000000000000")
                    {
                        _logger.LogError(
                            "ARTIFACT_ID_ZERO UETR={Uetr} PID={Pid} KoreId={KoreId}: " +
                            "Artifact writer returned an all-zero artifactId (TxId={TxId}). " +
                            "This indicates the artifact-writer service is disconnected or unavailable. " +
                            "Refusing to proceed — RAIL_DISPATCH must remain blocked until a valid artifact exists.",
                            req.Uetr, req.Pid, koreId, anchor.TxId ?? "(null)");
                        throw new InvalidOperationException(
                            $"Artifact writer returned an all-zero artifactId for UETR={req.Uetr} PID={req.Pid}. " +
                            "Ensure the artifact-writer deployment is healthy and gRPC port 50051 is reachable before retrying postpaymentreport.");
                    }

                    artifacts.Add(new ArtifactRecord(artifactId, ArtifactType.TamperLockCertJson.ToString(), $"urn:korechain:tx:{anchor.TxId}", anchor.AnchorHash, koreId, anchor.Timestamp));
                    await _events.PublishAsync("settlement.completion", new { type = SettlementEventNames.AntiTamperLocked, uetr = req.Uetr, pid = req.Pid, koreId, anchor.AnchorHash, anchor.TxId, anchor.Network }, ct);
                    events.Add(SettlementEventNames.AntiTamperLocked);
                    await _ull.BroadcastAsync(koreId, req.Uetr, req.Pid, anchor.TxId, ct);
                }
                catch (InvalidOperationException ex) when (!ex.Message.StartsWith("Artifact writer returned", StringComparison.Ordinal))
                {
                    // Hard fail: do not silently continue without a real artifact.
                    // A missing artifact means RAIL_DISPATCH must stay blocked.
                    _logger.LogError(ex,
                        "ARTIFACT_WRITER_ERROR UETR={Uetr} PID={Pid} KoreId={KoreId}: " +
                        "KoreChain anchoring failed — postpaymentreport cannot complete without a valid artifact. " +
                        "RAIL_DISPATCH must remain blocked.",
                        req.Uetr, req.Pid, koreId);
                    throw;
                }
                catch (HttpRequestException ex)
                {
                    // Hard fail: gRPC service unreachable — ensure artifact-writer pod is healthy.
                    _logger.LogError(ex,
                        "ARTIFACT_WRITER_UNREACHABLE UETR={Uetr} PID={Pid} KoreId={KoreId}: " +
                        "KoreChain gRPC service is unreachable — ensure the artifact-writer pod is healthy and port 50051 is reachable. " +
                        "RAIL_DISPATCH must remain blocked.",
                        req.Uetr, req.Pid, koreId);
                    throw new InvalidOperationException(
                        $"Artifact writer is unreachable for UETR={req.Uetr}: {ex.Message}", ex);
                }
            }

            await _events.PublishAsync("settlement.completion", new { type = SettlementEventNames.ReportPackReady, uetr = req.Uetr, pid = req.Pid, koreId }, ct);
            events.Add(SettlementEventNames.ReportPackReady);

            await _events.PublishAsync("settlement.completion", new { type = SettlementEventNames.WorkflowDone, uetr = req.Uetr, pid = req.Pid, koreId }, ct);
            events.Add(SettlementEventNames.WorkflowDone);

            var result = new OrchestrationResult(OrchestrationStatus.Completed.ToString(), koreId, artifacts, events, meta);
            await _idemp.SetAsync(scope, key, result, ttl);
            return result;
        }
    }
}
