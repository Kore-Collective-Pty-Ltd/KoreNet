using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace Sentinel.Core.Services.Infinity;

public class InfinityLedgerService : IInfinityLedgerService
{
    private readonly HttpClient _http;
    private readonly ILogger<InfinityLedgerService> _logger;
    private readonly string _endpoint;

    public InfinityLedgerService(HttpClient http, ILogger<InfinityLedgerService> logger)
    {
        _http = http;
        _logger = logger;
        _endpoint = Environment.GetEnvironmentVariable("INFINITY_ENDPOINT")
            ?? throw new InvalidOperationException("INFINITY_ENDPOINT is not configured.");
    }

    public async Task<InfinityLedgerEntry> RecordInfinityTransactionAsync(InfinityTransactionRequest req, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/ledger/record", req, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<InfinityLedgerEntry>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from ledger record.");
    }

    public async Task<InfinityLedgerSnapshot> GetLedgerSnapshotAsync(string ledgerId, DateTime? asOf = null, CancellationToken ct = default)
    {
        var url = asOf.HasValue ? $"{_endpoint}/ledger/{ledgerId}/snapshot?asOf={asOf.Value:O}" : $"{_endpoint}/ledger/{ledgerId}/snapshot";
        var resp = await _http.GetAsync(url, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<InfinityLedgerSnapshot>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from ledger snapshot.");
    }

    public async Task<LedgerSyncUniversal> SyncUniversalLedgerAsync(LedgerSyncUniversalRequest req, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/ledger/sync/universal", req, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<LedgerSyncUniversal>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from universal ledger sync.");
    }

    public async Task<CrossChainLedgerResult> ReconcileCrossChainAsync(string[] chainIds, DateTime from, DateTime to, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/ledger/cross-chain/reconcile", new { chainIds, from, to }, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<CrossChainLedgerResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from cross-chain reconcile.");
    }

    public async Task<InfinitySettlementResult> SettleInfinityAsync(InfinitySettlementRequest req, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/ledger/settle", req, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<InfinitySettlementResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from infinity settlement.");
    }

    public async Task<LedgerProofBundle> GenerateLedgerProofBundleAsync(string ledgerId, string[] entryIds, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/ledger/{ledgerId}/proof-bundle", new { entryIds }, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<LedgerProofBundle>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from ledger proof bundle.");
    }

    public async Task<InfinityLedgerAudit> AuditInfinityLedgerAsync(string ledgerId, DateTime from, DateTime to, CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/ledger/{ledgerId}/audit?from={from:O}&to={to:O}", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<InfinityLedgerAudit>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from ledger audit.");
    }

    public async Task<UniversalBalanceSheet> GetUniversalBalanceSheetAsync(string entityId, CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/ledger/balance/{entityId}", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<UniversalBalanceSheet>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from universal balance sheet.");
    }

    public async Task<KoreChainLedgerSync> SyncKoreChainAsync(string koreChainId, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/ledger/korechain/{koreChainId}/sync", new { }, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<KoreChainLedgerSync>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from KoreChain sync.");
    }

    public async Task<BALKCIntegrationResult> SyncBALKCAsync(BALKCLedgerRequest req, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/ledger/balkc/sync", req, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<BALKCIntegrationResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from BALKC sync.");
    }

    public async Task<LedgerComplianceResult> ValidateLedgerComplianceAsync(string ledgerId, string[] frameworks, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/ledger/{ledgerId}/compliance", new { frameworks }, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<LedgerComplianceResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from ledger compliance.");
    }

    public async Task<QuantumSettlementProof> GenerateQuantumSettlementProofAsync(string settlementId, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/ledger/settlement/{settlementId}/quantum-proof", new { }, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<QuantumSettlementProof>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from quantum settlement proof.");
    }

    public async Task<InfinityLedgerHealth> GetLedgerHealthAsync(CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/ledger/health", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<InfinityLedgerHealth>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from ledger health.");
    }

    public async Task<CrossJurisdictionLedger> GetCrossJurisdictionLedgerAsync(string entityId, string[] jurisdictions, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/ledger/cross-jurisdiction", new { entityId, jurisdictions }, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<CrossJurisdictionLedger>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from cross-jurisdiction ledger.");
    }

    public async Task<LedgerImmutabilityProof> VerifyLedgerImmutabilityAsync(string ledgerId, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/ledger/{ledgerId}/immutability/verify", new { }, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<LedgerImmutabilityProof>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from ledger immutability.");
    }

    public async Task<InfinityLedgerStats> GetLedgerStatsAsync(DateTime from, DateTime to, CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/ledger/stats?from={from:O}&to={to:O}", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<InfinityLedgerStats>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from ledger stats.");
    }

    public async Task<SovereignLedgerAttestation> AttestSovereignLedgerAsync(string ledgerId, string sovereignAuth, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/ledger/{ledgerId}/attest", new { sovereignAuth }, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<SovereignLedgerAttestation>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from sovereign ledger attestation.");
    }

    public async Task<LedgerReplayResult> ReplayLedgerAsync(string ledgerId, DateTime from, DateTime to, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/ledger/{ledgerId}/replay", new { from, to }, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<LedgerReplayResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from ledger replay.");
    }

    public async Task<InfinityLedgerExport> ExportLedgerAsync(string ledgerId, string format, CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/ledger/{ledgerId}/export?format={format}", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<InfinityLedgerExport>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from ledger export.");
    }

    public async Task<MultiRailReconciliation> ReconcileAllRailsAsync(string entityId, DateTime date, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/ledger/reconcile/all-rails", new { entityId, date }, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<MultiRailReconciliation>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from all-rails reconciliation.");
    }
}

public class UniversalOracleNetworkService : IUniversalOracleNetworkService
{
    private readonly HttpClient _http;
    private readonly ILogger<UniversalOracleNetworkService> _logger;
    private readonly string _endpoint;

    public UniversalOracleNetworkService(HttpClient http, ILogger<UniversalOracleNetworkService> logger)
    {
        _http = http;
        _logger = logger;
        _endpoint = Environment.GetEnvironmentVariable("INFINITY_ENDPOINT")
            ?? throw new InvalidOperationException("INFINITY_ENDPOINT is not configured.");
    }

    public async Task<UniversalOracleResult> FetchOracleDataAsync(OracleNetworkQuery query, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/oracle/fetch", query, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<UniversalOracleResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from oracle fetch.");
    }

    public async Task<PriceFeedResult> GetUniversalPriceFeedAsync(string[] instruments, string currency, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/oracle/price-feed", new { instruments, currency }, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<PriceFeedResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from price feed.");
    }

    public async Task<LegalOracleResult> FetchLegalDataAsync(LegalOracleQuery query, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/oracle/legal", query, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<LegalOracleResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from legal oracle.");
    }

    public async Task<SovereignOracleResult> FetchSovereignDataAsync(SovereignOracleQuery query, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/oracle/sovereign", query, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<SovereignOracleResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from sovereign oracle.");
    }

    public async Task<RegulatoryOracleResult> FetchRegulatoryDataAsync(RegulatoryOracleQuery query, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/oracle/regulatory", query, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<RegulatoryOracleResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from regulatory oracle.");
    }

    public async Task<OracleNetworkHealth> GetOracleNetworkHealthAsync(CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/oracle/health", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<OracleNetworkHealth>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from oracle health.");
    }

    public async Task<OracleConsensusResult> GetOracleConsensusAsync(string[] oracleIds, string dataKey, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/oracle/consensus", new { oracleIds, dataKey }, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<OracleConsensusResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from oracle consensus.");
    }

    public async Task<OracleProofBundle> GenerateOracleProofBundleAsync(string queryId, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/oracle/{queryId}/proof-bundle", new { }, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<OracleProofBundle>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from oracle proof bundle.");
    }

    public async Task<AggregatedOracleResult> AggregateMultiSourceAsync(MultiSourceOracleRequest req, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/oracle/aggregate", req, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<AggregatedOracleResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from oracle aggregation.");
    }

    public async Task<OracleSubscription> SubscribeToOracleFeedAsync(OracleFeedSubscription subscription, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/oracle/subscribe", subscription, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<OracleSubscription>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from oracle subscription.");
    }

    public async Task<OracleHistoryResult> GetOracleHistoryAsync(string dataKey, DateTime from, DateTime to, CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/oracle/history/{dataKey}?from={from:O}&to={to:O}", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<OracleHistoryResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from oracle history.");
    }

    public async Task<KoreChainOracleResult> FetchKoreChainOracleAsync(string dataType, string koreChainId, CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/oracle/korechain/{koreChainId}/{dataType}", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<KoreChainOracleResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from KoreChain oracle.");
    }

    public async Task<CrossChainPriceResult> GetCrossChainPricesAsync(string[] chainIds, string[] symbols, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/oracle/cross-chain-prices", new { chainIds, symbols }, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<CrossChainPriceResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from cross-chain prices.");
    }

    public async Task<OracleReliabilityScore> GetOracleReliabilityScoreAsync(string oracleId, CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/oracle/{oracleId}/reliability", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<OracleReliabilityScore>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from oracle reliability.");
    }

    public async Task<OracleAnomalyAlert> DetectOracleAnomaliesAsync(string dataKey, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/oracle/anomaly/{dataKey}", new { }, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<OracleAnomalyAlert>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from oracle anomaly detection.");
    }
}

public class InfinityPaymentRouterService : IInfinityPaymentRouterService
{
    private readonly HttpClient _http;
    private readonly ILogger<InfinityPaymentRouterService> _logger;
    private readonly string _endpoint;

    public InfinityPaymentRouterService(HttpClient http, ILogger<InfinityPaymentRouterService> logger)
    {
        _http = http;
        _logger = logger;
        _endpoint = Environment.GetEnvironmentVariable("INFINITY_ENDPOINT")
            ?? throw new InvalidOperationException("INFINITY_ENDPOINT is not configured.");
    }

    public async Task<InfinityRouteResult> RoutePaymentAsync(InfinityPaymentRequest req, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/router/route", req, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<InfinityRouteResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from payment routing.");
    }

    public async Task<RailSelectionResult> SelectOptimalRailAsync(PaymentRailQuery query, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/router/select-rail", query, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<RailSelectionResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from rail selection.");
    }

    public async Task<SWIFTRouteResult> RouteSWIFTAsync(SWIFTPaymentRequest req, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/router/swift", req, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<SWIFTRouteResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from SWIFT routing.");
    }

    public async Task<SEPARouteResult> RouteSEPAAsync(SEPAPaymentRequest req, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/router/sepa", req, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<SEPARouteResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from SEPA routing.");
    }

    public async Task<RTGSRouteResult> RouteRTGSAsync(RTGSPaymentRequest req, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/router/rtgs", req, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<RTGSRouteResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from RTGS routing.");
    }

    public async Task<CBDCRouteResult> RouteCBDCAsync(CBDCPaymentRequest req, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/router/cbdc", req, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<CBDCRouteResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from CBDC routing.");
    }

    public async Task<BlockchainRouteResult> RouteBlockchainAsync(BlockchainPaymentRequest req, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/router/blockchain", req, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<BlockchainRouteResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from blockchain routing.");
    }

    public async Task<KoreChainRouteResult> RouteKoreChainAsync(KoreChainPaymentRequest req, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/router/korechain", req, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<KoreChainRouteResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from KoreChain routing.");
    }

    public async Task<MultiRailRouteResult> RouteMultiRailAsync(MultiRailPaymentRequest req, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/router/multi-rail", req, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<MultiRailRouteResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from multi-rail routing.");
    }

    public async Task<PaymentRouterHealth> GetRouterHealthAsync(CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/router/health", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<PaymentRouterHealth>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from router health.");
    }

    public async Task<RailAvailability> GetRailAvailabilityAsync(string[] railIds, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/router/rails/availability", new { railIds }, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<RailAvailability>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from rail availability.");
    }

    public async Task<FeeEstimateResult> EstimateRoutingFeesAsync(InfinityPaymentRequest req, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/router/estimate-fees", req, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<FeeEstimateResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from fee estimate.");
    }

    public async Task<RoutingAnalytics> GetRoutingAnalyticsAsync(DateTime from, DateTime to, CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/router/analytics?from={from:O}&to={to:O}", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<RoutingAnalytics>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from routing analytics.");
    }

    public async Task<PaymentTrackingResult> TrackPaymentAsync(string paymentId, CancellationToken ct = default)
    {
        var resp = await _http.GetAsync($"{_endpoint}/router/track/{paymentId}", ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<PaymentTrackingResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from payment tracking.");
    }

    public async Task<FailoverRouteResult> ExecuteFailoverRouteAsync(string paymentId, string reason, CancellationToken ct = default)
    {
        var resp = await _http.PostAsJsonAsync($"{_endpoint}/router/{paymentId}/failover", new { reason }, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<FailoverRouteResult>(cancellationToken: ct)
            ?? throw new InvalidOperationException("Null response from failover route.");
    }
}
