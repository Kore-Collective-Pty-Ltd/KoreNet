using System.Collections.Generic;
using System.Text.Json.Serialization;
using System.Threading;
using System.Threading.Tasks;
using KoreNetMobileApp.Services.Api;
using Microsoft.Extensions.Logging;

namespace KoreNetMobileApp.Services
{
    /// <summary>
    /// Observability reads across the KoreNet estate. Every method returns real
    /// backend data or an explicit UNAVAILABLE/UNKNOWN state — the previous
    /// implementation returned hardcoded sync percentages, fabricated trace
    /// depths and invented quantum state, which has been removed. "No data" is
    /// always rendered as unavailable, never as nominal.
    /// </summary>
    public class OmniViewService
    {
        private readonly KoreNetApiClient _apiClient;
        private readonly EcosystemGatewayService _gateway;
        private readonly ILogger<OmniViewService> _logger;

        public OmniViewService(KoreNetApiClient apiClient, EcosystemGatewayService gateway,
            ILogger<OmniViewService> logger)
        {
            _apiClient = apiClient;
            _gateway = gateway;
            _logger = logger;
        }

        /// <summary>
        /// Ecosystem overview. Module health comes from real probes; the other
        /// panels report UNAVAILABLE when their observability endpoints do not
        /// answer — they are not populated with synthetic defaults.
        /// </summary>
        public async Task<EcosystemOverview> GetEcosystemOverviewAsync(CancellationToken cancellationToken = default)
        {
            var overview = new EcosystemOverview
            {
                Timestamp = DateTime.UtcNow,
                Status = "OPERATIONAL"
            };

            try
            {
                overview.ModuleHealth = await _gateway.GetEcosystemHealthAsync(cancellationToken);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Module health probe sweep failed");
                overview.Status = "DEGRADED";
            }

            var ledger = await _apiClient.GetAsync<LedgerSyncStatus>("observability/ledgers", cancellationToken);
            overview.LedgerStatus = ledger.Success ? ledger.Data : null;
            overview.LedgerStatusAvailable = ledger.Success;
            if (!ledger.Success) overview.Status = "DEGRADED";

            var metrics = await _apiClient.GetAsync<TransactionMetrics>("observability/metrics", cancellationToken);
            overview.TransactionMetrics = metrics.Success ? metrics.Data : null;
            overview.TransactionMetricsAvailable = metrics.Success;
            if (!metrics.Success) overview.Status = "DEGRADED";

            var personas = await _apiClient.GetAsync<List<PersonaStatus>>("observability/personas", cancellationToken);
            overview.PersonaStatuses = personas.Success ? personas.Data : null;
            overview.PersonaStatusesAvailable = personas.Success;

            return overview;
        }

        /// <summary>
        /// Real trace lookup. Returns Status = "UNAVAILABLE" with no synthetic
        /// nodes when the observability backend cannot answer.
        /// </summary>
        public async Task<TransactionTrace> GetTransactionTraceAsync(string transactionId,
            CancellationToken cancellationToken = default)
        {
            var result = await _apiClient.GetAsync<TransactionTrace>(
                $"observability/trace/{Uri.EscapeDataString(transactionId)}", cancellationToken);

            if (result.Success && result.Data is not null)
                return result.Data;

            return new TransactionTrace
            {
                TransactionId = transactionId,
                Timestamp = DateTime.UtcNow,
                Status = "UNAVAILABLE",
                Error = result.Error?.UserMessage
            };
        }

        /// <summary>Real ledger sync state; null when unavailable.</summary>
        public async Task<LedgerSyncStatus?> GetLedgerStatusAsync(CancellationToken cancellationToken = default)
        {
            var result = await _apiClient.GetAsync<LedgerSyncStatus>("observability/ledgers", cancellationToken);
            return result.Success ? result.Data : null;
        }

        public async Task<TransactionMetrics?> GetTransactionMetricsAsync(CancellationToken cancellationToken = default)
        {
            var result = await _apiClient.GetAsync<TransactionMetrics>("observability/metrics", cancellationToken);
            return result.Success ? result.Data : null;
        }

        public async Task<List<PersonaStatus>?> GetPersonaStatusesAsync(CancellationToken cancellationToken = default)
        {
            var result = await _apiClient.GetAsync<List<PersonaStatus>>("observability/personas", cancellationToken);
            return result.Success ? result.Data : null;
        }

        public async Task<List<EcosystemEvent>?> GetRecentEventsAsync(int count = 50,
            CancellationToken cancellationToken = default)
        {
            var result = await _apiClient.GetAsync<List<EcosystemEvent>>(
                $"observability/events?count={count}", cancellationToken);
            return result.Success ? result.Data : null;
        }
    }

    // ---- Observability models: availability flags carry honesty to the UI ----

    public class EcosystemOverview
    {
        public DateTime Timestamp { get; set; }
        public string Status { get; set; } = "UNKNOWN";
        public ModuleHealthReport? ModuleHealth { get; set; }
        public LedgerSyncStatus? LedgerStatus { get; set; }
        public bool LedgerStatusAvailable { get; set; }
        public TransactionMetrics? TransactionMetrics { get; set; }
        public bool TransactionMetricsAvailable { get; set; }
        public List<PersonaStatus>? PersonaStatuses { get; set; }
        public bool PersonaStatusesAvailable { get; set; }
    }

    public class TransactionTrace
    {
        [JsonPropertyName("transactionId")] public string TransactionId { get; set; } = string.Empty;
        [JsonPropertyName("traceLevel")] public int TraceLevel { get; set; }
        [JsonPropertyName("timestamp")] public DateTime Timestamp { get; set; }
        [JsonPropertyName("status")] public string Status { get; set; } = "UNKNOWN";
        [JsonPropertyName("error")] public string? Error { get; set; }
        [JsonPropertyName("traceLevels")] public List<TraceLevelDetail>? TraceLevels { get; set; }
    }

    public class TraceLevelDetail
    {
        [JsonPropertyName("level")] public int Level { get; set; }
        [JsonPropertyName("levelName")] public string? LevelName { get; set; }
        [JsonPropertyName("status")] public string? Status { get; set; }
        [JsonPropertyName("details")] public Dictionary<string, object>? Details { get; set; }
    }

    public class LedgerSyncStatus
    {
        [JsonPropertyName("ullStatus")] public LedgerLayerStatus? ULLStatus { get; set; }
        [JsonPropertyName("ualStatus")] public LedgerLayerStatus? UALStatus { get; set; }
        [JsonPropertyName("ublStatus")] public LedgerLayerStatus? UBLStatus { get; set; }
        [JsonPropertyName("koreLedgerStatus")] public LedgerLayerStatus? KoreLedgerStatus { get; set; }
        [JsonPropertyName("coreLedgerStatus")] public LedgerLayerStatus? CoreLedgerStatus { get; set; }
        [JsonPropertyName("syncPercentage")] public double? SyncPercentage { get; set; }
        [JsonPropertyName("lastFullSync")] public DateTime? LastFullSync { get; set; }
    }

    public class LedgerLayerStatus
    {
        [JsonPropertyName("layerName")] public string? LayerName { get; set; }
        [JsonPropertyName("isOnline")] public bool IsOnline { get; set; }
        [JsonPropertyName("lastSyncTime")] public DateTime? LastSyncTime { get; set; }
        [JsonPropertyName("blockHeight")] public long? BlockHeight { get; set; }
        [JsonPropertyName("pendingTransactions")] public int? PendingTransactions { get; set; }
    }

    public class TransactionMetrics
    {
        [JsonPropertyName("totalTransactions24h")] public int TotalTransactions24h { get; set; }
        [JsonPropertyName("totalVolume24h")] public decimal TotalVolume24h { get; set; }
        [JsonPropertyName("averageTransactionTimeSeconds")] public double? AverageTransactionTimeSeconds { get; set; }
        [JsonPropertyName("successRate")] public double SuccessRate { get; set; }
        [JsonPropertyName("pendingTransactions")] public int PendingTransactions { get; set; }
        [JsonPropertyName("failedTransactions24h")] public int FailedTransactions24h { get; set; }
        [JsonPropertyName("timestamp")] public DateTime Timestamp { get; set; }
    }

    public class PersonaStatus
    {
        [JsonPropertyName("personaId")] public string? PersonaId { get; set; }
        [JsonPropertyName("name")] public string? Name { get; set; }
        [JsonPropertyName("isActive")] public bool IsActive { get; set; }
        [JsonPropertyName("lastActivity")] public DateTime? LastActivity { get; set; }
    }

    public class EcosystemEvent
    {
        [JsonPropertyName("eventId")] public string? EventId { get; set; }
        [JsonPropertyName("eventType")] public string? EventType { get; set; }
        [JsonPropertyName("severity")] public string? Severity { get; set; }
        [JsonPropertyName("message")] public string? Message { get; set; }
        [JsonPropertyName("module")] public string? Module { get; set; }
        [JsonPropertyName("timestamp")] public DateTime Timestamp { get; set; }
    }
}
