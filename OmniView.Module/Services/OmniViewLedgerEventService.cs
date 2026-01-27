using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Caching.Memory;
using OmniView.Module.Interfaces;
using OmniView.Module.Models;

namespace OmniView.Module.Services
{
    public class OmniViewLedgerEventService : IOmniViewLedgerEventService
    {
        private readonly ILogger<OmniViewLedgerEventService> _logger;
        private readonly IConfiguration _configuration;
        private readonly IMemoryCache _cache;
        private readonly HttpClient _httpClient;
        private readonly ConcurrentDictionary<string, LedgerEvent> _ledgerEvents;
        private readonly string _fabricDataEndpoint;
        private readonly string _koreLedgerEndpoint;
        private readonly string _ullEndpoint;

        public OmniViewLedgerEventService(
            ILogger<OmniViewLedgerEventService> logger,
            IConfiguration configuration,
            IMemoryCache cache,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _configuration = configuration;
            _cache = cache;
            _httpClient = httpClientFactory.CreateClient("OmniView");
            _ledgerEvents = new ConcurrentDictionary<string, LedgerEvent>();
            
            _fabricDataEndpoint = _configuration["OmniView:FabricDataEndpoint"] ?? "https://fabric-data.korenet.cloud";
            _koreLedgerEndpoint = _configuration["OmniView:KoreLedgerEndpoint"] ?? "https://ledger.korenet.cloud";
            _ullEndpoint = _configuration["OmniView:ULLEndpoint"] ?? "https://ull.korenet.cloud";
        }

        public async Task<List<LedgerEvent>> GetLedgerEventsAsync(
            string vaultId, 
            DateTime fromDate, 
            DateTime toDate, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("Fetching ledger events for vault {VaultId} from {FromDate} to {ToDate}",
                vaultId, fromDate, toDate);

            var cacheKey = $"ledger_events_{vaultId}_{fromDate:yyyyMMdd}_{toDate:yyyyMMdd}";
            
            if (_cache.TryGetValue(cacheKey, out List<LedgerEvent>? cachedEvents) && cachedEvents != null)
            {
                _logger.LogDebug("Returning cached ledger events for vault {VaultId}", vaultId);
                return cachedEvents;
            }

            var events = new List<LedgerEvent>();

            try
            {
                var fabricDataEvents = await FetchFromFabricDataAsync(vaultId, fromDate, toDate, ct);
                events.AddRange(fabricDataEvents);

                var koreLedgerEvents = await FetchFromKoreLedgerAsync(vaultId, fromDate, toDate, ct);
                events.AddRange(koreLedgerEvents);

                var ullEvents = await FetchFromULLAsync(vaultId, fromDate, toDate, ct);
                events.AddRange(ullEvents);

                events = events
                    .GroupBy(e => e.EventId)
                    .Select(g => MergeLedgerEvents(g.ToList()))
                    .OrderBy(e => e.Timestamp)
                    .ToList();

                foreach (var evt in events)
                {
                    _ledgerEvents.TryAdd(evt.EventId, evt);
                }

                _cache.Set(cacheKey, events, TimeSpan.FromMinutes(5));

                _logger.LogInformation("Retrieved {Count} ledger events for vault {VaultId}", events.Count, vaultId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching ledger events for vault {VaultId}", vaultId);
            }

            return events;
        }

        public async Task<List<LedgerEvent>> GetLedgerEventsByKoreIdAsync(string koreId, CancellationToken ct = default)
        {
            _logger.LogInformation("Fetching ledger events by KoreId {KoreId}", koreId);

            var events = _ledgerEvents.Values
                .Where(e => e.KoreId == koreId)
                .OrderBy(e => e.Timestamp)
                .ToList();

            if (events.Count == 0)
            {
                try
                {
                    var response = await _httpClient.GetAsync(
                        $"{_koreLedgerEndpoint}/api/v1/events/by-koreid/{koreId}", ct);
                    
                    if (response.IsSuccessStatusCode)
                    {
                        var content = await response.Content.ReadAsStringAsync(ct);
                        var fetchedEvents = System.Text.Json.JsonSerializer.Deserialize<List<LedgerEvent>>(content,
                            new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                        
                        if (fetchedEvents != null)
                        {
                            events = fetchedEvents;
                            foreach (var evt in events)
                            {
                                _ledgerEvents.TryAdd(evt.EventId, evt);
                            }
                        }
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Error fetching ledger events by KoreId {KoreId}", koreId);
                }
            }

            return events;
        }

        public async Task<List<LedgerEvent>> GetLedgerEventsByUETRAsync(string uetr, CancellationToken ct = default)
        {
            _logger.LogInformation("Fetching ledger events by UETR {UETR}", uetr);

            var events = _ledgerEvents.Values
                .Where(e => e.UETR == uetr)
                .OrderBy(e => e.Timestamp)
                .ToList();

            if (events.Count == 0)
            {
                try
                {
                    var response = await _httpClient.GetAsync(
                        $"{_koreLedgerEndpoint}/api/v1/events/by-uetr/{uetr}", ct);
                    
                    if (response.IsSuccessStatusCode)
                    {
                        var content = await response.Content.ReadAsStringAsync(ct);
                        var fetchedEvents = System.Text.Json.JsonSerializer.Deserialize<List<LedgerEvent>>(content,
                            new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                        
                        if (fetchedEvents != null)
                        {
                            events = fetchedEvents;
                            foreach (var evt in events)
                            {
                                _ledgerEvents.TryAdd(evt.EventId, evt);
                            }
                        }
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Error fetching ledger events by UETR {UETR}", uetr);
                }
            }

            return events;
        }

        public async Task<LedgerEvent> TrackLedgerEventAsync(LedgerEvent ledgerEvent, CancellationToken ct = default)
        {
            _logger.LogInformation("Tracking ledger event {EventId}", ledgerEvent.EventId);

            if (string.IsNullOrEmpty(ledgerEvent.EventId))
            {
                // PRODUCTION: Event ID generation requires real KoreID service integration
                // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            }

            ledgerEvent.Timestamp = DateTime.UtcNow;

            _ledgerEvents.AddOrUpdate(ledgerEvent.EventId, ledgerEvent, (key, existing) => ledgerEvent);

            try
            {
                var json = System.Text.Json.JsonSerializer.Serialize(ledgerEvent);
                var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");
                
                await _httpClient.PostAsync($"{_koreLedgerEndpoint}/api/v1/events", content, ct);
                
                _logger.LogInformation("Ledger event {EventId} tracked successfully", ledgerEvent.EventId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error persisting ledger event {EventId}", ledgerEvent.EventId);
            }

            return ledgerEvent;
        }

        public async Task<bool> ReconcileLedgerEventAsync(string eventId, CancellationToken ct = default)
        {
            _logger.LogInformation("Reconciling ledger event {EventId}", eventId);

            if (!_ledgerEvents.TryGetValue(eventId, out var ledgerEvent))
            {
                _logger.LogWarning("Ledger event {EventId} not found for reconciliation", eventId);
                return false;
            }

            try
            {
                var isValid = await ValidateLedgerEventAsync(ledgerEvent, ct);
                
                if (isValid)
                {
                    ledgerEvent.IsReconciled = true;
                    ledgerEvent.ReconciliationStatus = "RECONCILED";
                    ledgerEvent.VisibilityState = VisibilityState.Available;
                    
                    _ledgerEvents[eventId] = ledgerEvent;

                    await BroadcastReconciliationToULLAsync(ledgerEvent, ct);
                    
                    _logger.LogInformation("Ledger event {EventId} reconciled successfully", eventId);
                    return true;
                }
                else
                {
                    ledgerEvent.IsReconciled = false;
                    ledgerEvent.ReconciliationStatus = "FAILED_VALIDATION";
                    ledgerEvent.VisibilityState = VisibilityState.Flagged;
                    
                    _ledgerEvents[eventId] = ledgerEvent;
                    
                    _logger.LogWarning("Ledger event {EventId} failed reconciliation validation", eventId);
                    return false;
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error reconciling ledger event {EventId}", eventId);
                return false;
            }
        }

        public async Task<List<LedgerEvent>> GetUnreconciledEventsAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Fetching unreconciled ledger events");

            var unreconciledEvents = _ledgerEvents.Values
                .Where(e => !e.IsReconciled)
                .OrderBy(e => e.Timestamp)
                .ToList();

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{_koreLedgerEndpoint}/api/v1/events/unreconciled", ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var fetchedEvents = System.Text.Json.JsonSerializer.Deserialize<List<LedgerEvent>>(content,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                    
                    if (fetchedEvents != null)
                    {
                        foreach (var evt in fetchedEvents)
                        {
                            if (!unreconciledEvents.Any(e => e.EventId == evt.EventId))
                            {
                                unreconciledEvents.Add(evt);
                                _ledgerEvents.TryAdd(evt.EventId, evt);
                            }
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching unreconciled events from KoreLedger");
            }

            _logger.LogInformation("Found {Count} unreconciled ledger events", unreconciledEvents.Count);
            return unreconciledEvents;
        }

        public async Task<LedgerVisibilitySummary> GetLedgerVisibilitySummaryAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Generating ledger visibility summary");

            var allEvents = _ledgerEvents.Values.ToList();

            var summary = new LedgerVisibilitySummary
            {
                TotalLedgerEntries = allEvents.Count,
                ReconciledEntries = allEvents.Count(e => e.IsReconciled),
                UnreconciledEntries = allEvents.Count(e => !e.IsReconciled),
                FlaggedEntries = allEvents.Count(e => e.VisibilityState == VisibilityState.Flagged),
                TotalDebitAmount = allEvents.Where(e => e.EventType == "DEBIT").Sum(e => e.Amount),
                TotalCreditAmount = allEvents.Where(e => e.EventType == "CREDIT").Sum(e => e.Amount),
                EntriesByState = allEvents
                    .GroupBy(e => e.VisibilityState.ToString())
                    .ToDictionary(g => g.Key, g => g.Count())
            };

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{_koreLedgerEndpoint}/api/v1/summary", ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var remoteSummary = System.Text.Json.JsonSerializer.Deserialize<LedgerVisibilitySummary>(content,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                    
                    if (remoteSummary != null)
                    {
                        summary.TotalLedgerEntries = Math.Max(summary.TotalLedgerEntries, remoteSummary.TotalLedgerEntries);
                        summary.ReconciledEntries = Math.Max(summary.ReconciledEntries, remoteSummary.ReconciledEntries);
                        summary.UnreconciledEntries = Math.Max(summary.UnreconciledEntries, remoteSummary.UnreconciledEntries);
                        summary.TotalDebitAmount = Math.Max(summary.TotalDebitAmount, remoteSummary.TotalDebitAmount);
                        summary.TotalCreditAmount = Math.Max(summary.TotalCreditAmount, remoteSummary.TotalCreditAmount);
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching ledger summary from KoreLedger");
            }

            _logger.LogInformation("Ledger visibility summary: {Total} total, {Reconciled} reconciled, {Unreconciled} unreconciled",
                summary.TotalLedgerEntries, summary.ReconciledEntries, summary.UnreconciledEntries);

            return summary;
        }

        private async Task<List<LedgerEvent>> FetchFromFabricDataAsync(
            string vaultId, 
            DateTime fromDate, 
            DateTime toDate, 
            CancellationToken ct)
        {
            var events = new List<LedgerEvent>();

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{_fabricDataEndpoint}/api/v1/ledger/events?vaultId={vaultId}&from={fromDate:O}&to={toDate:O}", ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var fetchedEvents = System.Text.Json.JsonSerializer.Deserialize<List<LedgerEvent>>(content,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                    
                    if (fetchedEvents != null)
                    {
                        foreach (var evt in fetchedEvents)
                        {
                            evt.SourceSystem = "FabricData";
                        }
                        events.AddRange(fetchedEvents);
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching events from FabricData for vault {VaultId}", vaultId);
            }

            return events;
        }

        private async Task<List<LedgerEvent>> FetchFromKoreLedgerAsync(
            string vaultId, 
            DateTime fromDate, 
            DateTime toDate, 
            CancellationToken ct)
        {
            var events = new List<LedgerEvent>();

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{_koreLedgerEndpoint}/api/v1/events?vaultId={vaultId}&from={fromDate:O}&to={toDate:O}", ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var fetchedEvents = System.Text.Json.JsonSerializer.Deserialize<List<LedgerEvent>>(content,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                    
                    if (fetchedEvents != null)
                    {
                        foreach (var evt in fetchedEvents)
                        {
                            evt.SourceSystem = "KoreLedger";
                        }
                        events.AddRange(fetchedEvents);
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching events from KoreLedger for vault {VaultId}", vaultId);
            }

            return events;
        }

        private async Task<List<LedgerEvent>> FetchFromULLAsync(
            string vaultId, 
            DateTime fromDate, 
            DateTime toDate, 
            CancellationToken ct)
        {
            var events = new List<LedgerEvent>();

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{_ullEndpoint}/api/v1/broadcasts?vaultId={vaultId}&from={fromDate:O}&to={toDate:O}", ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var fetchedEvents = System.Text.Json.JsonSerializer.Deserialize<List<LedgerEvent>>(content,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                    
                    if (fetchedEvents != null)
                    {
                        foreach (var evt in fetchedEvents)
                        {
                            evt.SourceSystem = "ULL";
                        }
                        events.AddRange(fetchedEvents);
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching events from ULL for vault {VaultId}", vaultId);
            }

            return events;
        }

        private LedgerEvent MergeLedgerEvents(List<LedgerEvent> events)
        {
            if (events.Count == 1)
                return events[0];

            var merged = events[0];
            
            foreach (var evt in events.Skip(1))
            {
                if (string.IsNullOrEmpty(merged.UETR) && !string.IsNullOrEmpty(evt.UETR))
                    merged.UETR = evt.UETR;
                
                if (string.IsNullOrEmpty(merged.PID) && !string.IsNullOrEmpty(evt.PID))
                    merged.PID = evt.PID;
                
                if (string.IsNullOrEmpty(merged.BlockchainAnchor) && !string.IsNullOrEmpty(evt.BlockchainAnchor))
                    merged.BlockchainAnchor = evt.BlockchainAnchor;

                foreach (var kvp in evt.Metadata)
                {
                    if (!merged.Metadata.ContainsKey(kvp.Key))
                        merged.Metadata[kvp.Key] = kvp.Value;
                }

                if (!merged.IsReconciled && evt.IsReconciled)
                {
                    merged.IsReconciled = true;
                    merged.ReconciliationStatus = evt.ReconciliationStatus;
                }
            }

            return merged;
        }

        private async Task<bool> ValidateLedgerEventAsync(LedgerEvent ledgerEvent, CancellationToken ct)
        {
            if (ledgerEvent.Amount <= 0)
            {
                _logger.LogWarning("Ledger event {EventId} has invalid amount: {Amount}", 
                    ledgerEvent.EventId, ledgerEvent.Amount);
                return false;
            }

            if (string.IsNullOrEmpty(ledgerEvent.Currency))
            {
                _logger.LogWarning("Ledger event {EventId} has no currency", ledgerEvent.EventId);
                return false;
            }

            if (string.IsNullOrEmpty(ledgerEvent.VaultId))
            {
                _logger.LogWarning("Ledger event {EventId} has no vault ID", ledgerEvent.EventId);
                return false;
            }

            if (ledgerEvent.HoldState != HoldState.None)
            {
                _logger.LogWarning("Ledger event {EventId} has hold state: {HoldState}", 
                    ledgerEvent.EventId, ledgerEvent.HoldState);
                return false;
            }

            return true;
        }

        private async Task BroadcastReconciliationToULLAsync(LedgerEvent ledgerEvent, CancellationToken ct)
        {
            try
            {
                var broadcastPayload = new
                {
                    EventId = ledgerEvent.EventId,
                    KoreId = ledgerEvent.KoreId,
                    UETR = ledgerEvent.UETR,
                    VaultId = ledgerEvent.VaultId,
                    Amount = ledgerEvent.Amount,
                    Currency = ledgerEvent.Currency,
                    ReconciliationStatus = ledgerEvent.ReconciliationStatus,
                    Timestamp = DateTime.UtcNow
                };

                var json = System.Text.Json.JsonSerializer.Serialize(broadcastPayload);
                var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");
                
                await _httpClient.PostAsync($"{_ullEndpoint}/api/v1/broadcast/reconciliation", content, ct);
                
                _logger.LogInformation("Reconciliation broadcast sent to ULL for event {EventId}", ledgerEvent.EventId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error broadcasting reconciliation to ULL for event {EventId}", ledgerEvent.EventId);
            }
        }
    }
}
