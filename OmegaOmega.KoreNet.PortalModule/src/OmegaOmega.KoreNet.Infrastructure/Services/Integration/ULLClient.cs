using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.Config.Options;

namespace OmegaOmega.KoreNet.Infrastructure.Services.Integration
{
    public class ULLClient : BaseKoreNetClient, IULLClient
    {
        public ULLClient(
            HttpClient httpClient,
            ILogger<ULLClient> logger,
            IOptions<KoreNetOptions> options) : base(httpClient, logger, options)
        {
        }

        public async Task<ULLDashboard> GetDashboardAsync(CancellationToken ct = default)
        {
            Logger.LogInformation("Getting ULL dashboard");
            var result = await GetAsync<ULLDashboard>("/ull/dashboard", ct);
            return result ?? new ULLDashboard { LastUpdated = DateTime.UtcNow };
        }

        public async Task<ULLBroadcastResponse> BroadcastAsync(ULLBroadcastPayload payload, CancellationToken ct = default)
        {
            Logger.LogInformation("Broadcasting to ULL for transaction {TransactionId}", payload.TransactionId);
            var result = await PostAsync<ULLBroadcastPayload, ULLBroadcastResponse>("/ull/broadcast", payload, ct);
            return result ?? new ULLBroadcastResponse { Success = false, ErrorMessage = "Failed to broadcast" };
        }

        public async Task<ULLBroadcastStatus> GetBroadcastStatusAsync(string broadcastId, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting broadcast status for {BroadcastId}", broadcastId);
            var result = await GetAsync<ULLBroadcastStatus>($"/ull/broadcasts/{broadcastId}", ct);
            return result ?? new ULLBroadcastStatus { BroadcastId = broadcastId, Status = "UNKNOWN" };
        }

        public async Task<List<ULLBroadcastRecord>> GetBroadcastHistoryAsync(ULLHistoryQuery query, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting broadcast history");
            var queryParams = new List<string>();
            if (!string.IsNullOrEmpty(query.TransactionId)) queryParams.Add($"transactionId={query.TransactionId}");
            if (!string.IsNullOrEmpty(query.SettlementId)) queryParams.Add($"settlementId={query.SettlementId}");
            if (!string.IsNullOrEmpty(query.EventType)) queryParams.Add($"eventType={query.EventType}");
            if (!string.IsNullOrEmpty(query.Status)) queryParams.Add($"status={query.Status}");
            queryParams.Add($"pageSize={query.PageSize}");
            queryParams.Add($"pageNumber={query.PageNumber}");
            
            var queryString = queryParams.Count > 0 ? "?" + string.Join("&", queryParams) : "";
            var result = await GetAsync<List<ULLBroadcastRecord>>($"/ull/broadcasts{queryString}", ct);
            return result ?? new List<ULLBroadcastRecord>();
        }

        public async Task<List<ULLTarget>> GetTargetSystemsAsync(CancellationToken ct = default)
        {
            Logger.LogInformation("Getting ULL target systems");
            var result = await GetAsync<List<ULLTarget>>("/ull/targets", ct);
            return result ?? new List<ULLTarget>();
        }

        public async Task<ULLTargetStatus> GetTargetStatusAsync(string targetId, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting target status for {TargetId}", targetId);
            var result = await GetAsync<ULLTargetStatus>($"/ull/targets/{targetId}", ct);
            return result ?? new ULLTargetStatus { TargetId = targetId, Status = "UNKNOWN" };
        }

        public async Task<ULLSyncResult> SyncWithTargetAsync(string targetId, CancellationToken ct = default)
        {
            Logger.LogInformation("Syncing with target {TargetId}", targetId);
            var result = await PostAsync<object, ULLSyncResult>($"/ull/targets/{targetId}/sync", new { }, ct);
            return result ?? new ULLSyncResult { Success = false, TargetId = targetId, ErrorMessage = "Failed to sync" };
        }

        public async Task<ULLLedgerEntry> GetLedgerEntryAsync(string entryId, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting ledger entry {EntryId}", entryId);
            var result = await GetAsync<ULLLedgerEntry>($"/ull/ledger/{entryId}", ct);
            return result ?? new ULLLedgerEntry { EntryId = entryId, Status = "UNKNOWN" };
        }

        public async Task<List<ULLLedgerEntry>> QueryLedgerAsync(ULLLedgerQuery query, CancellationToken ct = default)
        {
            Logger.LogInformation("Querying ULL ledger");
            var queryParams = new List<string>();
            if (!string.IsNullOrEmpty(query.TransactionId)) queryParams.Add($"transactionId={query.TransactionId}");
            if (!string.IsNullOrEmpty(query.EntryType)) queryParams.Add($"entryType={query.EntryType}");
            if (!string.IsNullOrEmpty(query.Account)) queryParams.Add($"account={query.Account}");
            queryParams.Add($"pageSize={query.PageSize}");
            queryParams.Add($"pageNumber={query.PageNumber}");
            
            var queryString = queryParams.Count > 0 ? "?" + string.Join("&", queryParams) : "";
            var result = await GetAsync<List<ULLLedgerEntry>>($"/ull/ledger{queryString}", ct);
            return result ?? new List<ULLLedgerEntry>();
        }

        public async Task<ULLReconciliationResult> ReconcileAsync(ULLReconciliationRequest request, CancellationToken ct = default)
        {
            Logger.LogInformation("Reconciling ULL with target {TargetId}", request.TargetId);
            var result = await PostAsync<ULLReconciliationRequest, ULLReconciliationResult>("/ull/reconcile", request, ct);
            return result ?? new ULLReconciliationResult { Success = false, ErrorMessage = "Failed to reconcile" };
        }
    }
}
