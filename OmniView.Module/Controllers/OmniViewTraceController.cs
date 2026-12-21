using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using OmniView.Module.Interfaces;
using OmniView.Module.Models;

namespace OmniView.Module.Controllers
{
    [ApiController]
    [Route("api/v1/omniview/traces")]
    [Produces("application/json")]
    public class OmniViewTraceController : ControllerBase
    {
        private readonly ILogger<OmniViewTraceController> _logger;
        private readonly IOmniViewVaultBankTraceService _traceService;

        public OmniViewTraceController(
            ILogger<OmniViewTraceController> logger,
            IOmniViewVaultBankTraceService traceService)
        {
            _logger = logger;
            _traceService = traceService;
        }

        /// <summary>
        /// Trace Vault To Bank.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("vault-to-bank")]
        public async Task<ActionResult<VaultBankTrace>> TraceVaultToBank(
            [FromQuery] string vaultId,
            [FromQuery] string bankCode,
            [FromQuery] DateTime fromDate,
            [FromQuery] DateTime toDate,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Tracing vault {VaultId} to bank {BankCode}", vaultId, bankCode);
            var trace = await _traceService.TraceVaultToBankAsync(vaultId, bankCode, fromDate, toDate, ct);
            return Ok(trace);
        }

        /// <summary>
        /// Get All Traces.
        /// </summary>
        /// <param name="fromDate">The date value.</param>
        /// <param name="toDate">The date value.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet]
        public async Task<ActionResult<List<VaultBankTrace>>> GetAllTraces(
            [FromQuery] DateTime fromDate,
            [FromQuery] DateTime toDate,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Getting all traces from {FromDate} to {ToDate}", fromDate, toDate);
            var traces = await _traceService.GetAllTracesAsync(fromDate, toDate, ct);
            return Ok(traces);
        }

        /// <summary>
        /// Identify Missing Postings.
        /// </summary>
        /// <param name="vaultId">The unique identifier.</param>
        /// <param name="bankCode">The bankCode parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("missing-postings")]
        public async Task<ActionResult<List<MissingPosting>>> IdentifyMissingPostings(
            [FromQuery] string vaultId,
            [FromQuery] string bankCode,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Identifying missing postings for vault {VaultId} and bank {BankCode}", vaultId, bankCode);
            var postings = await _traceService.IdentifyMissingPostingsAsync(vaultId, bankCode, ct);
            return Ok(postings);
        }

        /// <summary>
        /// Create Repair Job.
        /// </summary>
        /// <param name="missingPosting">The missingPosting parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("repair-job")]
        public async Task<ActionResult<RepairJob>> CreateRepairJob(
            [FromBody] MissingPosting missingPosting,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Creating repair job for missing posting {PostingId}", missingPosting.PostingId);
            var repairJob = await _traceService.CreateRepairJobAsync(missingPosting, ct);
            return Ok(repairJob);
        }

        /// <summary>
        /// Generate Bank Officer Letter.
        /// </summary>
        /// <param name="bankCode">The bankCode parameter.</param>
        /// <param name="missingPostings">The missingPostings parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("bank-officer-letter")]
        public async Task<ActionResult<BankOfficerLetter>> GenerateBankOfficerLetter(
            [FromQuery] string bankCode,
            [FromBody] List<MissingPosting> missingPostings,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Generating bank officer letter for bank {BankCode}", bankCode);
            var letter = await _traceService.GenerateBankOfficerLetterAsync(bankCode, missingPostings, ct);
            return Ok(letter);
        }

        /// <summary>
        /// Get Vault Visibility Summary.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("vault-summary")]
        public async Task<ActionResult<VaultVisibilitySummary>> GetVaultVisibilitySummary(CancellationToken ct)
        {
            _logger.LogInformation("API: Getting vault visibility summary");
            var summary = await _traceService.GetVaultVisibilitySummaryAsync(ct);
            return Ok(summary);
        }

        /// <summary>
        /// Get Bank Visibility Summary.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("bank-summary")]
        public async Task<ActionResult<BankVisibilitySummary>> GetBankVisibilitySummary(CancellationToken ct)
        {
            _logger.LogInformation("API: Getting bank visibility summary");
            var summary = await _traceService.GetBankVisibilitySummaryAsync(ct);
            return Ok(summary);
        }
    }
}
