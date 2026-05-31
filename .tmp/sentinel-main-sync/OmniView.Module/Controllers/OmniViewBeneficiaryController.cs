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

        /// <summary>
        /// Extract Beneficiaries.
        /// </summary>
        /// <param name="fromDate">The date value.</param>
        /// <param name="toDate">The date value.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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

        /// <summary>
        /// Get All Beneficiaries.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet]
        public async Task<ActionResult<List<Beneficiary>>> GetAllBeneficiaries(CancellationToken ct)
        {
            _logger.LogInformation("API: Getting all beneficiaries");
            var beneficiaries = await _beneficiaryService.GetAllBeneficiariesAsync(ct);
            return Ok(beneficiaries);
        }

        /// <summary>
        /// Get Beneficiary By Id.
        /// </summary>
        /// <param name="beneficiaryId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{beneficiaryId}")]
        public async Task<ActionResult<Beneficiary>> GetBeneficiaryById(
            string beneficiaryId,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Getting beneficiary {BeneficiaryId}", beneficiaryId);
            var beneficiary = await _beneficiaryService.GetBeneficiaryByIdAsync(beneficiaryId, ct);
            return Ok(beneficiary);
        }

        /// <summary>
        /// Deduplicate Beneficiaries.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("deduplicate")]
        public async Task<ActionResult<List<Beneficiary>>> DeduplicateBeneficiaries(CancellationToken ct)
        {
            _logger.LogInformation("API: Deduplicating beneficiaries");
            var beneficiaries = await _beneficiaryService.DeduplicateBeneficiariesAsync(ct);
            return Ok(beneficiaries);
        }

        /// <summary>
        /// Sync Beneficiaries With Kore Id.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("sync-koreid")]
        public async Task<ActionResult<int>> SyncBeneficiariesWithKoreId(CancellationToken ct)
        {
            _logger.LogInformation("API: Syncing beneficiaries with KoreID");
            var syncedCount = await _beneficiaryService.SyncBeneficiariesWithKoreIdAsync(ct);
            return Ok(new { SyncedCount = syncedCount });
        }

        /// <summary>
        /// Generate Beneficiary Report.
        /// </summary>
        /// <param name="fromDate">The date value.</param>
        /// <param name="toDate">The date value.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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

        /// <summary>
        /// Create Or Update Beneficiary.
        /// </summary>
        /// <param name="beneficiary">The beneficiary parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
