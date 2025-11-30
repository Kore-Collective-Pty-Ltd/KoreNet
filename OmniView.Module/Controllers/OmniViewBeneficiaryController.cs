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
    [Route("api/v1/omniview/beneficiaries")]
    [Produces("application/json")]
    public class OmniViewBeneficiaryController : ControllerBase
    {
        private readonly ILogger<OmniViewBeneficiaryController> _logger;
        private readonly IOmniViewBeneficiaryIntelligenceService _beneficiaryService;

        public OmniViewBeneficiaryController(
            ILogger<OmniViewBeneficiaryController> logger,
            IOmniViewBeneficiaryIntelligenceService beneficiaryService)
        {
            _logger = logger;
            _beneficiaryService = beneficiaryService;
        }

        [HttpPost("extract")]
        public async Task<ActionResult<BeneficiaryIntelligenceResult>> ExtractBeneficiaries(
            [FromQuery] DateTime fromDate,
            [FromQuery] DateTime toDate,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Extracting beneficiaries from {FromDate} to {ToDate}", fromDate, toDate);
            var result = await _beneficiaryService.ExtractBeneficiariesAsync(fromDate, toDate, ct);
            return Ok(result);
        }

        [HttpGet]
        public async Task<ActionResult<List<Beneficiary>>> GetAllBeneficiaries(CancellationToken ct)
        {
            _logger.LogInformation("API: Getting all beneficiaries");
            var beneficiaries = await _beneficiaryService.GetAllBeneficiariesAsync(ct);
            return Ok(beneficiaries);
        }

        [HttpGet("{beneficiaryId}")]
        public async Task<ActionResult<Beneficiary>> GetBeneficiaryById(
            string beneficiaryId,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Getting beneficiary {BeneficiaryId}", beneficiaryId);
            var beneficiary = await _beneficiaryService.GetBeneficiaryByIdAsync(beneficiaryId, ct);
            return Ok(beneficiary);
        }

        [HttpPost("deduplicate")]
        public async Task<ActionResult<List<Beneficiary>>> DeduplicateBeneficiaries(CancellationToken ct)
        {
            _logger.LogInformation("API: Deduplicating beneficiaries");
            var beneficiaries = await _beneficiaryService.DeduplicateBeneficiariesAsync(ct);
            return Ok(beneficiaries);
        }

        [HttpPost("sync-koreid")]
        public async Task<ActionResult<int>> SyncBeneficiariesWithKoreId(CancellationToken ct)
        {
            _logger.LogInformation("API: Syncing beneficiaries with KoreID");
            var syncedCount = await _beneficiaryService.SyncBeneficiariesWithKoreIdAsync(ct);
            return Ok(new { SyncedCount = syncedCount });
        }

        [HttpGet("report")]
        public async Task<ActionResult<OmniViewReport>> GenerateBeneficiaryReport(
            [FromQuery] DateTime fromDate,
            [FromQuery] DateTime toDate,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Generating beneficiary report from {FromDate} to {ToDate}", fromDate, toDate);
            var report = await _beneficiaryService.GenerateBeneficiaryReportAsync(fromDate, toDate, ct);
            return Ok(report);
        }

        [HttpPost]
        public async Task<ActionResult<Beneficiary>> CreateOrUpdateBeneficiary(
            [FromBody] Beneficiary beneficiary,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Creating/updating beneficiary");
            var result = await _beneficiaryService.CreateOrUpdateBeneficiaryAsync(beneficiary, ct);
            return Ok(result);
        }
    }
}
