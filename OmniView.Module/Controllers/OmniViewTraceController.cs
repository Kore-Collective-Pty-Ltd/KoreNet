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

        [HttpPost("repair-job")]
        public async Task<ActionResult<RepairJob>> CreateRepairJob(
            [FromBody] MissingPosting missingPosting,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Creating repair job for missing posting {PostingId}", missingPosting.PostingId);
            var repairJob = await _traceService.CreateRepairJobAsync(missingPosting, ct);
            return Ok(repairJob);
        }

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

        [HttpGet("vault-summary")]
        public async Task<ActionResult<VaultVisibilitySummary>> GetVaultVisibilitySummary(CancellationToken ct)
        {
            _logger.LogInformation("API: Getting vault visibility summary");
            var summary = await _traceService.GetVaultVisibilitySummaryAsync(ct);
            return Ok(summary);
        }

        [HttpGet("bank-summary")]
        public async Task<ActionResult<BankVisibilitySummary>> GetBankVisibilitySummary(CancellationToken ct)
        {
            _logger.LogInformation("API: Getting bank visibility summary");
            var summary = await _traceService.GetBankVisibilitySummaryAsync(ct);
            return Ok(summary);
        }
    }
}
