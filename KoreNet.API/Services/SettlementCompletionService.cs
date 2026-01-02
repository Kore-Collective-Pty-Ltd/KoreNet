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
            var scope = "settlement";
            var key = $"{req.Uetr}:{req.Pid}";
            var ttl = TimeSpan.FromSeconds(int.TryParse(_config["Idempotency:TTLSeconds"], out var s) ? s : 86400);

            var (exists, cached) = await _idemp.TryGetAsync(scope, key);
            if (exists && cached != null) return cached;

            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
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
                    artifacts.Add(new ArtifactRecord(Guid.Empty.ToString("N"), ArtifactType.TamperLockCertJson.ToString(), $"urn:korechain:tx:{anchor.TxId}", anchor.AnchorHash, koreId, anchor.Timestamp));
                    await _events.PublishAsync("settlement.completion", new { type = SettlementEventNames.AntiTamperLocked, uetr = req.Uetr, pid = req.Pid, koreId, anchor.AnchorHash, anchor.TxId, anchor.Network }, ct);
                    events.Add(SettlementEventNames.AntiTamperLocked);
                    await _ull.BroadcastAsync(koreId, req.Uetr, req.Pid, anchor.TxId, ct);
                }
                catch (InvalidOperationException ex)
                {
                    _logger.LogWarning(ex, "KoreChain anchoring failed for UETR={Uetr}, PID={Pid}, KoreID={KoreId}; continuing without tamper-lock anchor", req.Uetr, req.Pid, koreId);
                }
                catch (HttpRequestException ex)
                {
                    _logger.LogWarning(ex, "KoreChain anchoring failed for UETR={Uetr}, PID={Pid}, KoreID={KoreId}; continuing without tamper-lock anchor", req.Uetr, req.Pid, koreId);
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
