using GBCC.TransactionFlow.Models;
using GBCC.TransactionFlow.Services;
using Microsoft.AspNetCore.Mvc;

namespace GBCC.TransactionFlow.Controllers;

/// <summary>
/// REST API controller for the GBCC Transaction Flow Monitor Dashboard.
/// Provides external access to the KoreNet Live Dashboard data.
/// </summary>
[ApiController]
[Route("api/v1/gbcc")]
public class GbccDashboardController : ControllerBase
{
    private readonly IGbccPipelineOrchestrator _pipeline;
    private readonly IL5LedgerAuthorityService _ledgerAuthority;
    private readonly IL6AuditService _audit;
    private readonly IGbccAuthorityService _gbccAuthority;
    private readonly ILogger<GbccDashboardController> _logger;

    public GbccDashboardController(
        IGbccPipelineOrchestrator pipeline,
        IL5LedgerAuthorityService ledgerAuthority,
        IL6AuditService audit,
        IGbccAuthorityService gbccAuthority,
        ILogger<GbccDashboardController> logger)
    {
        _pipeline = pipeline;
        _ledgerAuthority = ledgerAuthority;
        _audit = audit;
        _gbccAuthority = gbccAuthority;
        _logger = logger;
    }

    /// <summary>
    /// KoreNet Live Dashboard - GBCC Transaction Flow Monitor summary.
    /// Returns Recognition Ledger pending, Settlement Ledger confirmed, flags, and totals.
    /// </summary>
    [HttpGet("dashboard")]
    [ProducesResponseType(typeof(GbccDashboardSummary), 200)]
    public async Task<IActionResult> GetDashboard(CancellationToken ct)
    {
        var summary = await _pipeline.GetDashboardSummaryAsync(ct);
        return Ok(summary);
    }

    /// <summary>
    /// Ingest and process a transaction through the full 7-layer GBCC pipeline.
    /// L1 → L2 → L3 → L4 → L5 → L6 → L7
    /// </summary>
    [HttpPost("transactions")]
    [ProducesResponseType(typeof(GbccPipelineResult), 200)]
    [ProducesResponseType(typeof(GbccPipelineResult), 400)]
    public async Task<IActionResult> ProcessTransaction([FromBody] IngestTransactionRequest request, CancellationToken ct)
    {
        if (!ModelState.IsValid)
            return BadRequest(ModelState);

        var result = await _pipeline.ProcessTransactionAsync(request, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    /// <summary>
    /// Get detailed transaction view with all layer results.
    /// </summary>
    [HttpGet("transactions/{transactionId}")]
    [ProducesResponseType(typeof(GbccTransaction), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetTransaction(string transactionId, CancellationToken ct)
    {
        var transaction = await _pipeline.GetTransactionDetailAsync(transactionId, ct);
        if (transaction == null)
            return NotFound(new { error = $"Transaction {transactionId} not found" });

        return Ok(transaction);
    }

    /// <summary>
    /// List all transactions with optional limit.
    /// </summary>
    [HttpGet("transactions")]
    [ProducesResponseType(typeof(List<GbccTransaction>), 200)]
    public async Task<IActionResult> ListTransactions([FromQuery] int limit = 100, CancellationToken ct = default)
    {
        var transactions = await _pipeline.GetAllTransactionsAsync(limit, ct);
        return Ok(transactions);
    }

    /// <summary>
    /// Get Recognition Ledger entries (pending promotion).
    /// </summary>
    [HttpGet("ledger/recognition")]
    [ProducesResponseType(typeof(List<RecognitionLedgerEntry>), 200)]
    public async Task<IActionResult> GetRecognitionLedger(CancellationToken ct)
    {
        var entries = await _ledgerAuthority.GetPendingRecognitionEntriesAsync(ct);
        return Ok(entries);
    }

    /// <summary>
    /// Get Settlement Ledger entries (promoted and confirmed).
    /// </summary>
    [HttpGet("ledger/settlement")]
    [ProducesResponseType(typeof(List<SettlementLedgerEntry>), 200)]
    public async Task<IActionResult> GetSettlementLedger([FromQuery] int limit = 100, CancellationToken ct = default)
    {
        var entries = await _ledgerAuthority.GetSettlementEntriesAsync(limit, ct);

        // W6 settlement-truth reporting: label each settlement-ledger entry
        // with its canonical evidence class. Internal promotion is not
        // beneficiary credit; entries without recorded facts are
        // PENDING_EVIDENCE/UNVERIFIED, never "settled".
        var truthSnapshot = PaymentTruthReporting.Snapshot();
        foreach (var entry in entries)
        {
            var truth = PaymentTruthReporting.Find(truthSnapshot, entry.TransactionId);
            entry.Metadata["canonicalEvidenceClass"] = truth?.CanonicalEvidenceClass ?? "PENDING_EVIDENCE";
            entry.Metadata["beneficiaryCreditVerified"] = (truth?.BeneficiaryCredited ?? false) ? "true" : "false";
            entry.Metadata["settlementTruthNote"] = truthSnapshot.StoreAvailable
                ? "Settlement-ledger promotion is an internal state; canonical evidence class above is the strongest recorded fact. Rail/destination facts are never beneficiary credit."
                : "Canonical payment-truth store unavailable — entry state is UNVERIFIED (fail-closed).";
        }

        return Ok(entries);
    }

    /// <summary>
    /// Get audit trail for a specific transaction.
    /// </summary>
    [HttpGet("audit/{transactionId}")]
    [ProducesResponseType(typeof(List<GbccAuditEntry>), 200)]
    public async Task<IActionResult> GetAuditTrail(string transactionId, CancellationToken ct)
    {
        var entries = await _audit.GetAuditTrailAsync(transactionId, ct);
        return Ok(entries);
    }

    /// <summary>
    /// Verify audit chain integrity for a transaction.
    /// </summary>
    [HttpGet("audit/{transactionId}/verify")]
    [ProducesResponseType(typeof(object), 200)]
    public async Task<IActionResult> VerifyAuditChain(string transactionId, CancellationToken ct)
    {
        var isValid = await _audit.VerifyAuditChainAsync(transactionId, ct);
        var entries = await _audit.GetAuditTrailAsync(transactionId, ct);

        return Ok(new
        {
            transactionId,
            chainValid = isValid,
            entryCount = entries.Count,
            verifiedAt = DateTime.UtcNow
        });
    }

    /// <summary>
    /// Get GBCC Authority SLA breaches.
    /// </summary>
    [HttpGet("authority/sla-breaches")]
    [ProducesResponseType(typeof(List<GbccTransaction>), 200)]
    public async Task<IActionResult> GetSlaBreaches(CancellationToken ct)
    {
        var breaches = await _gbccAuthority.GetSlaBreachesAsync(ct);
        return Ok(breaches);
    }

    /// <summary>
    /// Get GBCC bank profile.
    /// </summary>
    [HttpGet("authority/bank-profiles/{bankCode}")]
    [ProducesResponseType(typeof(GbccBankProfile), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetBankProfile(string bankCode, CancellationToken ct)
    {
        var profile = await _gbccAuthority.GetBankProfileAsync(bankCode, ct);
        if (profile == null)
            return NotFound(new { error = $"Bank profile not found for {bankCode}" });

        return Ok(profile);
    }
}
