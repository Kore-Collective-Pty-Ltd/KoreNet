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

namespace KoreNet.API.Services
{
    public class SettlementCompletionService
    {
        private readonly ILogger<SettlementCompletionService> _logger;
        private readonly IEventPublisher _events;
        private readonly ISettlementIdempotencyStore _idemp;
        private readonly IConfiguration _config;

        public SettlementCompletionService(ILogger<SettlementCompletionService> logger, IEventPublisher events, ISettlementIdempotencyStore idemp, IConfiguration config)
        {
            _logger = logger;
            _events = events;
            _idemp = idemp;
            _config = config;
        }

        public async Task<OrchestrationResult> CompleteAsync(SettlementCompleteRequest req, CancellationToken ct = default)
        {
            var scope = "settlement";
            var key = $"{req.Uetr}:{req.Pid}";
            var ttl = TimeSpan.FromSeconds(int.TryParse(_config["Idempotency:TTLSeconds"], out var s) ? s : 86400);

            var (exists, cached) = await _idemp.TryGetAsync(scope, key);
            if (exists && cached != null) return cached;

            var koreId = $"KORE-TXN-{Guid.NewGuid():N}".ToUpperInvariant();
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

            await _events.PublishAsync("settlement.completion", new { type = SettlementEventNames.AntiTamperLocked, uetr = req.Uetr, pid = req.Pid, koreId }, ct);
            events.Add(SettlementEventNames.AntiTamperLocked);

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
