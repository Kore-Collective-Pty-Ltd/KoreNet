using Microsoft.AspNetCore.Mvc;
using KoreNet.Forensics.Enums;
using KoreNet.Forensics.Models;
using KoreNet.Forensics.Services;

namespace KoreNet.Forensics.Controllers;

/// <summary>
/// Controller for Forensics operations.
/// Phase 4-5: Append-only forensic ledger and evidence bundle generation.
/// </summary>
[ApiController]
[Route("api/[controller]")]
public class ForensicsController : ControllerBase
{
    private readonly IForensicLedgerService _ledgerService;
    private readonly IEvidenceBundleGeneratorService _bundleService;
    private readonly ILogger<ForensicsController> _logger;

    public ForensicsController(
        IForensicLedgerService ledgerService,
        IEvidenceBundleGeneratorService bundleService,
        ILogger<ForensicsController> logger)
    {
        _ledgerService = ledgerService;
        _bundleService = bundleService;
        _logger = logger;
    }

    /// <summary>
    /// Creates a new entry in the append-only forensic ledger.
    /// </summary>
    [HttpPost("ledger/entry")]
    public async Task<ActionResult<CreateLedgerEntryResult>> CreateLedgerEntry([FromBody] CreateLedgerEntryRequest request)
    {
        _logger.LogInformation("Creating forensic ledger entry for {EventType}", request.EventType);
        var result = await _ledgerService.CreateEntryAsync(request);
        return Ok(result);
    }

    /// <summary>
    /// Gets a forensic ledger entry by ID.
    /// </summary>
    [HttpGet("ledger/entry/{entryId}")]
    public async Task<ActionResult<ForensicLedgerEntry>> GetLedgerEntry(string entryId)
    {
        var entry = await _ledgerService.GetEntryAsync(entryId);
        if (entry == null)
        {
            return NotFound();
        }
        return Ok(entry);
    }

    /// <summary>
    /// Gets all forensic ledger entries for a transaction.
    /// </summary>
    [HttpGet("ledger/transaction/{transactionId}")]
    public async Task<ActionResult<List<ForensicLedgerEntry>>> GetEntriesForTransaction(string transactionId)
    {
        var entries = await _ledgerService.GetEntriesForTransactionAsync(transactionId);
        return Ok(entries);
    }

    /// <summary>
    /// Gets all forensic ledger entries for a vault.
    /// </summary>
    [HttpGet("ledger/vault/{vaultId}")]
    public async Task<ActionResult<List<ForensicLedgerEntry>>> GetEntriesForVault(string vaultId)
    {
        var entries = await _ledgerService.GetEntriesForVaultAsync(vaultId);
        return Ok(entries);
    }

    /// <summary>
    /// Gets all forensic ledger entries for an anomaly.
    /// </summary>
    [HttpGet("ledger/anomaly/{anomalyId}")]
    public async Task<ActionResult<List<ForensicLedgerEntry>>> GetEntriesForAnomaly(string anomalyId)
    {
        var entries = await _ledgerService.GetEntriesForAnomalyAsync(anomalyId);
        return Ok(entries);
    }

    /// <summary>
    /// Gets forensic ledger entries within a time range.
    /// </summary>
    [HttpGet("ledger/time-range")]
    public async Task<ActionResult<List<ForensicLedgerEntry>>> GetEntriesByTimeRange(
        [FromQuery] DateTime startUtc,
        [FromQuery] DateTime endUtc)
    {
        var entries = await _ledgerService.GetEntriesByTimeRangeAsync(startUtc, endUtc);
        return Ok(entries);
    }

    /// <summary>
    /// Verifies the integrity of the forensic ledger chain.
    /// </summary>
    [HttpGet("ledger/verify")]
    public async Task<ActionResult<bool>> VerifyLedgerIntegrity()
    {
        var isValid = await _ledgerService.VerifyLedgerIntegrityAsync();
        return Ok(isValid);
    }

    /// <summary>
    /// Gets the latest entry hash for chain linking.
    /// </summary>
    [HttpGet("ledger/latest-hash")]
    public async Task<ActionResult<string>> GetLatestEntryHash()
    {
        var hash = await _ledgerService.GetLatestEntryHashAsync();
        return Ok(hash ?? "GENESIS");
    }

    /// <summary>
    /// Generates an evidence bundle.
    /// </summary>
    [HttpPost("bundle/generate")]
    public async Task<ActionResult<GenerateEvidenceBundleResult>> GenerateBundle([FromBody] GenerateEvidenceBundleRequest request)
    {
        _logger.LogInformation("Generating evidence bundle for {BundleType}, subject: {Subject}", request.BundleType, request.Subject);
        var result = await _bundleService.GenerateBundleAsync(request);
        return Ok(result);
    }

    /// <summary>
    /// Gets an evidence bundle by ID.
    /// </summary>
    [HttpGet("bundle/{bundleId}")]
    public async Task<ActionResult<EvidenceBundle>> GetBundle(string bundleId)
    {
        var bundle = await _bundleService.GetBundleAsync(bundleId);
        if (bundle == null)
        {
            return NotFound();
        }
        return Ok(bundle);
    }

    /// <summary>
    /// Gets all evidence bundles for a case.
    /// </summary>
    [HttpGet("bundle/case/{caseId}")]
    public async Task<ActionResult<List<EvidenceBundle>>> GetBundlesForCase(string caseId)
    {
        var bundles = await _bundleService.GetBundlesForCaseAsync(caseId);
        return Ok(bundles);
    }

    /// <summary>
    /// Gets all evidence bundles for an anomaly.
    /// </summary>
    [HttpGet("bundle/anomaly/{anomalyId}")]
    public async Task<ActionResult<List<EvidenceBundle>>> GetBundlesForAnomaly(string anomalyId)
    {
        var bundles = await _bundleService.GetBundlesForAnomalyAsync(anomalyId);
        return Ok(bundles);
    }

    /// <summary>
    /// Seals an evidence bundle (makes it immutable).
    /// </summary>
    [HttpPost("bundle/{bundleId}/seal")]
    public async Task<ActionResult<bool>> SealBundle(string bundleId, [FromQuery] string sealedBy)
    {
        _logger.LogInformation("Sealing evidence bundle {BundleId} by {SealedBy}", bundleId, sealedBy);
        var result = await _bundleService.SealBundleAsync(bundleId, sealedBy);
        return Ok(result);
    }

    /// <summary>
    /// Downloads the forensics-report.pdf from a bundle.
    /// </summary>
    [HttpGet("bundle/{bundleId}/forensics-report.pdf")]
    public async Task<IActionResult> DownloadForensicsReport(string bundleId)
    {
        var bundle = await _bundleService.GetBundleAsync(bundleId);
        if (bundle == null)
        {
            return NotFound();
        }
        return File(bundle.ForensicsReportPdf, "application/pdf", "forensics-report.pdf");
    }

    /// <summary>
    /// Downloads the event-timeline.json from a bundle.
    /// </summary>
    [HttpGet("bundle/{bundleId}/event-timeline.json")]
    public async Task<IActionResult> DownloadEventTimeline(string bundleId)
    {
        var bundle = await _bundleService.GetBundleAsync(bundleId);
        if (bundle == null)
        {
            return NotFound();
        }
        return File(bundle.EventTimelineJson, "application/json", "event-timeline.json");
    }

    /// <summary>
    /// Downloads the hash-proof.txt from a bundle.
    /// </summary>
    [HttpGet("bundle/{bundleId}/hash-proof.txt")]
    public async Task<IActionResult> DownloadHashProof(string bundleId)
    {
        var bundle = await _bundleService.GetBundleAsync(bundleId);
        if (bundle == null)
        {
            return NotFound();
        }
        return File(bundle.HashProofTxt, "text/plain", "hash-proof.txt");
    }
}
