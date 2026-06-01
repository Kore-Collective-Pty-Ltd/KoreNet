using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services.Infinity;

namespace Sentinel.API.Controllers;

[ApiController]
[Route("api/infinity")]
public class InfinityLedgerController : ControllerBase
{
    private readonly IInfinityLedgerService _ledger;
    private readonly IUniversalOracleNetworkService _oracle;
    private readonly IInfinityPaymentRouterService _router;

    public InfinityLedgerController(
        IInfinityLedgerService ledger,
        IUniversalOracleNetworkService oracle,
        IInfinityPaymentRouterService router)
    {
        _ledger = ledger;
        _oracle = oracle;
        _router = router;
    }

    // ── Infinity Ledger ──────────────────────────────────────────────

    [HttpPost("ledger/record")]
    public async Task<IActionResult> RecordTransaction([FromBody] InfinityTransactionRequest req, CancellationToken ct = default)
    {
        var result = await _ledger.RecordInfinityTransactionAsync(req, ct);
        return Ok(result);
    }

    [HttpGet("ledger/{ledgerId}/snapshot")]
    public async Task<IActionResult> GetLedgerSnapshot(string ledgerId, [FromQuery] DateTime? asOf = null, CancellationToken ct = default)
    {
        var result = await _ledger.GetLedgerSnapshotAsync(ledgerId, asOf, ct);
        return Ok(result);
    }

    [HttpPost("ledger/sync")]
    public async Task<IActionResult> SyncUniversalLedger([FromBody] LedgerSyncUniversalRequest req, CancellationToken ct = default)
    {
        var result = await _ledger.SyncUniversalLedgerAsync(req, ct);
        return Ok(result);
    }

    [HttpPost("ledger/cross-chain-reconcile")]
    public async Task<IActionResult> ReconcileCrossChain([FromBody] CrossChainReconcileRequest req, CancellationToken ct = default)
    {
        var result = await _ledger.ReconcileCrossChainAsync(req.ChainIds, req.From, req.To, ct);
        return Ok(result);
    }

    [HttpPost("ledger/settle")]
    public async Task<IActionResult> SettleInfinity([FromBody] InfinitySettlementRequest req, CancellationToken ct = default)
    {
        var result = await _ledger.SettleInfinityAsync(req, ct);
        return Ok(result);
    }

    [HttpPost("ledger/{ledgerId}/proof-bundle")]
    public async Task<IActionResult> GenerateProofBundle(string ledgerId, [FromBody] ProofBundleRequest req, CancellationToken ct = default)
    {
        var result = await _ledger.GenerateLedgerProofBundleAsync(ledgerId, req.EntryIds, ct);
        return Ok(result);
    }

    [HttpGet("ledger/{ledgerId}/audit")]
    public async Task<IActionResult> AuditLedger(string ledgerId, [FromQuery] DateTime? from, [FromQuery] DateTime? to, CancellationToken ct = default)
    {
        var result = await _ledger.AuditInfinityLedgerAsync(ledgerId, from ?? DateTime.UtcNow.AddDays(-30), to ?? DateTime.UtcNow, ct);
        return Ok(result);
    }

    [HttpGet("ledger/{entityId}/balance-sheet")]
    public async Task<IActionResult> GetBalanceSheet(string entityId, CancellationToken ct = default)
    {
        var result = await _ledger.GetUniversalBalanceSheetAsync(entityId, ct);
        return Ok(result);
    }

    [HttpPost("ledger/korechain-sync")]
    public async Task<IActionResult> SyncKoreChain([FromBody] KoreChainSyncRequest req, CancellationToken ct = default)
    {
        var result = await _ledger.SyncKoreChainAsync(req.KoreChainId, ct);
        return Ok(result);
    }

    [HttpPost("ledger/balkc-sync")]
    public async Task<IActionResult> SyncBALKC([FromBody] BALKCLedgerRequest req, CancellationToken ct = default)
    {
        var result = await _ledger.SyncBALKCAsync(req, ct);
        return Ok(result);
    }

    [HttpGet("ledger/{ledgerId}/compliance")]
    public async Task<IActionResult> ValidateLedgerCompliance(string ledgerId, [FromQuery] string[] frameworks, CancellationToken ct = default)
    {
        var result = await _ledger.ValidateLedgerComplianceAsync(ledgerId, frameworks, ct);
        return Ok(result);
    }

    [HttpGet("ledger/settlement/{settlementId}/quantum-proof")]
    public async Task<IActionResult> GetQuantumSettlementProof(string settlementId, CancellationToken ct = default)
    {
        var result = await _ledger.GenerateQuantumSettlementProofAsync(settlementId, ct);
        return Ok(result);
    }

    [HttpGet("ledger/health")]
    public async Task<IActionResult> GetLedgerHealth(CancellationToken ct = default)
    {
        var result = await _ledger.GetLedgerHealthAsync(ct);
        return Ok(result);
    }

    [HttpGet("ledger/{entityId}/cross-jurisdiction")]
    public async Task<IActionResult> GetCrossJurisdictionLedger(string entityId, [FromQuery] string[] jurisdictions, CancellationToken ct = default)
    {
        var result = await _ledger.GetCrossJurisdictionLedgerAsync(entityId, jurisdictions, ct);
        return Ok(result);
    }

    [HttpGet("ledger/{ledgerId}/immutability")]
    public async Task<IActionResult> VerifyImmutability(string ledgerId, CancellationToken ct = default)
    {
        var result = await _ledger.VerifyLedgerImmutabilityAsync(ledgerId, ct);
        return Ok(result);
    }

    [HttpGet("ledger/stats")]
    public async Task<IActionResult> GetLedgerStats([FromQuery] DateTime? from, [FromQuery] DateTime? to, CancellationToken ct = default)
    {
        var result = await _ledger.GetLedgerStatsAsync(from ?? DateTime.UtcNow.AddDays(-30), to ?? DateTime.UtcNow, ct);
        return Ok(result);
    }

    [HttpPost("ledger/{ledgerId}/attest")]
    public async Task<IActionResult> AttestLedger(string ledgerId, [FromBody] AttestLedgerRequest req, CancellationToken ct = default)
    {
        var result = await _ledger.AttestSovereignLedgerAsync(ledgerId, req.SovereignAuth, ct);
        return Ok(result);
    }

    [HttpPost("ledger/{ledgerId}/replay")]
    public async Task<IActionResult> ReplayLedger(string ledgerId, [FromBody] LedgerReplayRequest req, CancellationToken ct = default)
    {
        var result = await _ledger.ReplayLedgerAsync(ledgerId, req.From, req.To, ct);
        return Ok(result);
    }

    [HttpGet("ledger/{ledgerId}/export")]
    public async Task<IActionResult> ExportLedger(string ledgerId, [FromQuery] string format = "JSON", CancellationToken ct = default)
    {
        var result = await _ledger.ExportLedgerAsync(ledgerId, format, ct);
        return Ok(result);
    }

    [HttpGet("ledger/{entityId}/reconcile-all-rails")]
    public async Task<IActionResult> ReconcileAllRails(string entityId, [FromQuery] DateTime? date, CancellationToken ct = default)
    {
        var result = await _ledger.ReconcileAllRailsAsync(entityId, date ?? DateTime.UtcNow.Date, ct);
        return Ok(result);
    }

    // ── Universal Oracle Network ─────────────────────────────────────

    [HttpPost("oracle/query")]
    public async Task<IActionResult> QueryOracle([FromBody] OracleNetworkQuery query, CancellationToken ct = default)
    {
        var result = await _oracle.FetchOracleDataAsync(query, ct);
        return Ok(result);
    }

    [HttpGet("oracle/prices")]
    public async Task<IActionResult> GetPriceFeed([FromQuery] string[] instruments, [FromQuery] string currency = "USD", CancellationToken ct = default)
    {
        var result = await _oracle.GetUniversalPriceFeedAsync(instruments, currency, ct);
        return Ok(result);
    }

    [HttpPost("oracle/legal")]
    public async Task<IActionResult> FetchLegalData([FromBody] LegalOracleQuery query, CancellationToken ct = default)
    {
        var result = await _oracle.FetchLegalDataAsync(query, ct);
        return Ok(result);
    }

    [HttpPost("oracle/sovereign")]
    public async Task<IActionResult> FetchSovereignData([FromBody] SovereignOracleQuery query, CancellationToken ct = default)
    {
        var result = await _oracle.FetchSovereignDataAsync(query, ct);
        return Ok(result);
    }

    [HttpPost("oracle/regulatory")]
    public async Task<IActionResult> FetchRegulatoryData([FromBody] RegulatoryOracleQuery query, CancellationToken ct = default)
    {
        var result = await _oracle.FetchRegulatoryDataAsync(query, ct);
        return Ok(result);
    }

    [HttpGet("oracle/health")]
    public async Task<IActionResult> GetOracleHealth(CancellationToken ct = default)
    {
        var result = await _oracle.GetOracleNetworkHealthAsync(ct);
        return Ok(result);
    }

    [HttpPost("oracle/consensus")]
    public async Task<IActionResult> GetOracleConsensus([FromBody] OracleConsensusRequest req, CancellationToken ct = default)
    {
        var result = await _oracle.GetOracleConsensusAsync(req.OracleIds, req.DataKey, ct);
        return Ok(result);
    }

    [HttpGet("oracle/{queryId}/proof")]
    public async Task<IActionResult> GetOracleProofBundle(string queryId, CancellationToken ct = default)
    {
        var result = await _oracle.GenerateOracleProofBundleAsync(queryId, ct);
        return Ok(result);
    }

    [HttpPost("oracle/aggregate")]
    public async Task<IActionResult> AggregateOracles([FromBody] MultiSourceOracleRequest req, CancellationToken ct = default)
    {
        var result = await _oracle.AggregateMultiSourceAsync(req, ct);
        return Ok(result);
    }

    [HttpPost("oracle/subscribe")]
    public async Task<IActionResult> SubscribeToFeed([FromBody] OracleFeedSubscription subscription, CancellationToken ct = default)
    {
        var result = await _oracle.SubscribeToOracleFeedAsync(subscription, ct);
        return Ok(result);
    }

    [HttpGet("oracle/korechain/{koreChainId}")]
    public async Task<IActionResult> FetchKoreChainOracle(string koreChainId, [FromQuery] string dataType, CancellationToken ct = default)
    {
        var result = await _oracle.FetchKoreChainOracleAsync(dataType, koreChainId, ct);
        return Ok(result);
    }

    [HttpGet("oracle/cross-chain-prices")]
    public async Task<IActionResult> GetCrossChainPrices([FromQuery] string[] chainIds, [FromQuery] string[] symbols, CancellationToken ct = default)
    {
        var result = await _oracle.GetCrossChainPricesAsync(chainIds, symbols, ct);
        return Ok(result);
    }

    [HttpGet("oracle/{oracleId}/reliability")]
    public async Task<IActionResult> GetOracleReliability(string oracleId, CancellationToken ct = default)
    {
        var result = await _oracle.GetOracleReliabilityScoreAsync(oracleId, ct);
        return Ok(result);
    }

    [HttpGet("oracle/anomalies")]
    public async Task<IActionResult> DetectAnomalies([FromQuery] string dataKey, CancellationToken ct = default)
    {
        var result = await _oracle.DetectOracleAnomaliesAsync(dataKey, ct);
        return Ok(result);
    }

    // ── Infinity Payment Router ──────────────────────────────────────

    [HttpPost("router/route")]
    public async Task<IActionResult> RoutePayment([FromBody] InfinityPaymentRequest req, CancellationToken ct = default)
    {
        var result = await _router.RoutePaymentAsync(req, ct);
        return Ok(result);
    }

    [HttpPost("router/select-rail")]
    public async Task<IActionResult> SelectRail([FromBody] PaymentRailQuery query, CancellationToken ct = default)
    {
        var result = await _router.SelectOptimalRailAsync(query, ct);
        return Ok(result);
    }

    [HttpPost("router/swift")]
    public async Task<IActionResult> RouteSWIFT([FromBody] SWIFTPaymentRequest req, CancellationToken ct = default)
    {
        var result = await _router.RouteSWIFTAsync(req, ct);
        return Ok(result);
    }

    [HttpPost("router/sepa")]
    public async Task<IActionResult> RouteSEPA([FromBody] SEPAPaymentRequest req, CancellationToken ct = default)
    {
        var result = await _router.RouteSEPAAsync(req, ct);
        return Ok(result);
    }

    [HttpPost("router/rtgs")]
    public async Task<IActionResult> RouteRTGS([FromBody] RTGSPaymentRequest req, CancellationToken ct = default)
    {
        var result = await _router.RouteRTGSAsync(req, ct);
        return Ok(result);
    }

    [HttpPost("router/cbdc")]
    public async Task<IActionResult> RouteCBDC([FromBody] CBDCPaymentRequest req, CancellationToken ct = default)
    {
        var result = await _router.RouteCBDCAsync(req, ct);
        return Ok(result);
    }

    [HttpPost("router/blockchain")]
    public async Task<IActionResult> RouteBlockchain([FromBody] BlockchainPaymentRequest req, CancellationToken ct = default)
    {
        var result = await _router.RouteBlockchainAsync(req, ct);
        return Ok(result);
    }

    [HttpPost("router/korechain")]
    public async Task<IActionResult> RouteKoreChain([FromBody] KoreChainPaymentRequest req, CancellationToken ct = default)
    {
        var result = await _router.RouteKoreChainAsync(req, ct);
        return Ok(result);
    }

    [HttpPost("router/multi-rail")]
    public async Task<IActionResult> RouteMultiRail([FromBody] MultiRailPaymentRequest req, CancellationToken ct = default)
    {
        var result = await _router.RouteMultiRailAsync(req, ct);
        return Ok(result);
    }

    [HttpGet("router/health")]
    public async Task<IActionResult> GetRouterHealth(CancellationToken ct = default)
    {
        var result = await _router.GetRouterHealthAsync(ct);
        return Ok(result);
    }

    [HttpGet("router/rails")]
    public async Task<IActionResult> GetRailAvailability([FromQuery] string[] railIds, CancellationToken ct = default)
    {
        var result = await _router.GetRailAvailabilityAsync(railIds, ct);
        return Ok(result);
    }

    [HttpPost("router/estimate-fees")]
    public async Task<IActionResult> EstimateFees([FromBody] InfinityPaymentRequest req, CancellationToken ct = default)
    {
        var result = await _router.EstimateRoutingFeesAsync(req, ct);
        return Ok(result);
    }

    [HttpGet("router/analytics")]
    public async Task<IActionResult> GetRoutingAnalytics([FromQuery] DateTime? from, [FromQuery] DateTime? to, CancellationToken ct = default)
    {
        var result = await _router.GetRoutingAnalyticsAsync(from ?? DateTime.UtcNow.AddDays(-30), to ?? DateTime.UtcNow, ct);
        return Ok(result);
    }

    [HttpGet("router/payment/{paymentId}/track")]
    public async Task<IActionResult> TrackPayment(string paymentId, CancellationToken ct = default)
    {
        var result = await _router.TrackPaymentAsync(paymentId, ct);
        return Ok(result);
    }

    [HttpPost("router/payment/{paymentId}/failover")]
    public async Task<IActionResult> ExecuteFailover(string paymentId, [FromBody] FailoverRequest req, CancellationToken ct = default)
    {
        var result = await _router.ExecuteFailoverRouteAsync(paymentId, req.Reason, ct);
        return Ok(result);
    }
}

public class CrossChainReconcileRequest
{
    public string[] ChainIds { get; set; } = Array.Empty<string>();
    public DateTime From { get; set; }
    public DateTime To { get; set; }
}

public class ProofBundleRequest
{
    public string[] EntryIds { get; set; } = Array.Empty<string>();
}

public class KoreChainSyncRequest
{
    public string KoreChainId { get; set; } = string.Empty;
}

public class AttestLedgerRequest
{
    public string SovereignAuth { get; set; } = string.Empty;
}

public class LedgerReplayRequest
{
    public DateTime From { get; set; }
    public DateTime To { get; set; }
}

public class OracleConsensusRequest
{
    public string[] OracleIds { get; set; } = Array.Empty<string>();
    public string DataKey { get; set; } = string.Empty;
}

public class FailoverRequest
{
    public string Reason { get; set; } = string.Empty;
}
